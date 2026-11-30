import asyncio
import json
import re
from pathlib import Path
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse

import aiohttp
from playwright.async_api import async_playwright


CDP_URL = "http://127.0.0.1:9222"

OUTPUT_DIR = Path("expedia_assets")

# 다운로드할 호텔명
HOTEL_NAME = "hotel_name"


def make_safe_filename(name: str) -> str:
    """
    Windows에서 사용할 수 없는 문자를 제거한다.
    """
    name = re.sub(r'[<>:"/\\|?*]', "_", name)
    name = re.sub(r"\s+", " ", name).strip()

    return name[:150]


def get_original_url(url: str) -> str:
    """
    Expedia 이미지 URL에서 화면 표시용 resize 옵션을 제거/변경한다.

    현재 예:
        ?impolicy=resizecrop&ra=fit&rw=360&rh=240

    우선 resize 관련 파라미터를 제거해서 원본 요청을 시도한다.
    """

    parsed = urlparse(url)

    query = parse_qs(parsed.query)

    # 화면 표시용 크기 옵션 제거
    query.pop("rw", None)
    query.pop("rh", None)

    # ra는 resize 관련 옵션이므로 제거
    query.pop("ra", None)

    new_query = urlencode(query, doseq=True)

    return urlunparse(
        (
            parsed.scheme,
            parsed.netloc,
            parsed.path,
            parsed.params,
            new_query,
            parsed.fragment,
        )
    )


async def get_photo_urls(page):
    """
    현재 페이지에 표시된 Expedia Creator Toolbox 사진들의
    실제 img src를 수집한다.
    """

    images = page.locator("img.uitk-image-media")

    count = await images.count()

    print(f"현재 페이지 이미지: {count}개")

    results = []

    for i in range(count):
        image = images.nth(i)

        try:
            src = await image.get_attribute("src")
            alt = await image.get_attribute("alt")

            if not src:
                continue

            results.append(
                {
                    "src": src,
                    "alt": alt or "",
                }
            )

        except Exception as e:
            print(f"  이미지 {i + 1} 확인 실패: {e}")

    return results


async def get_page_info(page):
    """
    현재 사진 페이지의 페이지 범위 정보를 읽는다.

    예:
        Showing photos 1-10
    """

    locator = page.get_by_text(
        re.compile(r"Showing photos", re.IGNORECASE)
    )

    if await locator.count() == 0:
        return None

    try:
        text = (await locator.first.inner_text()).strip()

        match = re.search(
            r"Showing photos\s+(\d+)-(\d+)",
            text,
            re.IGNORECASE,
        )

        if match:
            start = int(match.group(1))
            end = int(match.group(2))

            return {
                "start": start,
                "end": end,
                "text": text,
            }

    except Exception:
        pass

    return None


async def collect_all_photos(page):
    """
    Creator Toolbox의 모든 사진 페이지를 순회하면서
    이미지 URL을 수집한다.
    """

    all_photos = []

    seen_urls = set()

    page_number = 1

    while True:

        print()
        print("=" * 70)
        print(f"사진 페이지 {page_number}")
        print("=" * 70)

        # --------------------------------------------------------------
        # 현재 페이지 이미지가 로드될 때까지 기다림
        # --------------------------------------------------------------
        try:
            await page.locator(
                "img.uitk-image-media"
            ).first.wait_for(
                state="attached",
                timeout=10000,
            )
        except Exception:
            print("이미지를 찾지 못했습니다.")

        # --------------------------------------------------------------
        # 현재 페이지 사진 범위
        # --------------------------------------------------------------
        page_info = await get_page_info(page)

        if page_info:
            print(
                f"현재 표시 범위: "
                f"{page_info['start']}-{page_info['end']}"
            )

        # --------------------------------------------------------------
        # 이미지 URL 수집
        # --------------------------------------------------------------
        photos = await get_photo_urls(page)

        if not photos:
            print("사진이 없습니다.")
            break

        new_count = 0

        for photo in photos:

            src = photo["src"]

            if src in seen_urls:
                continue

            seen_urls.add(src)

            original_url = get_original_url(src)

            photo_data = {
                "index": len(all_photos) + 1,
                "page": page_number,
                "thumbnail_url": src,
                "download_url": original_url,
                "alt": photo["alt"],
            }

            all_photos.append(photo_data)

            new_count += 1

            print(
                f"[{photo_data['index']:03d}] "
                f"{photo['alt'][:60]}"
            )

            print(
                f"      {original_url}"
            )

        print()
        print(f"이번 페이지 신규 사진: {new_count}")
        print(f"현재까지 총 사진: {len(all_photos)}")

        # --------------------------------------------------------------
        # Next page 버튼 찾기
        #
        # HTML:
        # <button>
        #   <svg aria-label="Next page">
        # --------------------------------------------------------------
        next_button = page.locator(
            'button:has(svg[aria-label="Next page"])'
        )

        if await next_button.count() == 0:
            print("Next page 버튼이 없습니다.")
            break

        next_button = next_button.first

        # disabled 여부 확인
        disabled = await next_button.is_disabled()

        if disabled:
            print("Next page 버튼이 비활성화되었습니다.")
            break

        # --------------------------------------------------------------
        # 현재 URL / 현재 첫 번째 이미지 기억
        # --------------------------------------------------------------
        before_url = page.url

        before_images = await page.locator(
            "img.uitk-image-media"
        ).all()

        before_first_src = None

        if before_images:
            try:
                before_first_src = await before_images[0].get_attribute(
                    "src"
                )
            except Exception:
                pass

        print("→ Next page 클릭")

        # --------------------------------------------------------------
        # 클릭
        # --------------------------------------------------------------
        await next_button.click()

        # --------------------------------------------------------------
        # 페이지 내용 변경 대기
        # --------------------------------------------------------------
        try:
            await page.wait_for_function(
                """
                ({beforeUrl, beforeSrc}) => {
                    const img = document.querySelector(
                        'img.uitk-image-media'
                    );

                    if (!img) {
                        return false;
                    }

                    const currentSrc = img.getAttribute('src');

                    return (
                        location.href !== beforeUrl ||
                        currentSrc !== beforeSrc
                    );
                }
                """,
                arg={
                    "beforeUrl": before_url,
                    "beforeSrc": before_first_src,
                },
                timeout=10000,
            )

        except Exception:
            # URL이나 첫 번째 이미지가 변하지 않는 경우에도
            # 잠시 기다린 후 다시 확인
            await page.wait_for_timeout(1000)

        page_number += 1

    return all_photos


async def download_images(photos, hotel_dir):
    """
    수집한 이미지 URL을 직접 다운로드한다.
    """

    image_dir = hotel_dir / "images"

    image_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    print()
    print("=" * 70)
    print("이미지 다운로드")
    print("=" * 70)

    timeout = aiohttp.ClientTimeout(total=60)

    connector = aiohttp.TCPConnector(
        limit=5
    )

    async with aiohttp.ClientSession(
        timeout=timeout,
        connector=connector,
        headers={
            "User-Agent": (
                "Mozilla/5.0 "
                "(Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 "
                "(KHTML, like Gecko) "
                "Chrome/153.0.0.0 Safari/537.36"
            )
        },
    ) as session:

        for photo in photos:

            index = photo["index"]

            url = photo["download_url"]

            parsed = urlparse(url)

            filename = Path(
                parsed.path
            ).name

            if not filename:
                filename = f"{index:03d}.jpg"

            # 혹시 파일명이 중복될 경우 방지
            filename = make_safe_filename(filename)

            filename = (
                f"{index:03d}_{filename}"
            )

            output_path = image_dir / filename

            print()
            print(
                f"[{index:03d}/{len(photos):03d}] "
                f"{filename}"
            )

            try:

                async with session.get(
                    url,
                    allow_redirects=True,
                ) as response:

                    if response.status != 200:

                        print(
                            f"  ❌ HTTP {response.status}"
                        )

                        continue

                    content = await response.read()

                    if not content:
                        print("  ❌ 빈 파일")
                        continue

                    output_path.write_bytes(content)

                    print(
                        f"  ✓ {len(content) / 1024:.1f} KB"
                    )

                    photo["downloaded_file"] = str(
                        output_path
                    )

                    photo["download_status"] = "success"

            except Exception as e:

                print(
                    f"  ❌ 다운로드 실패: {e}"
                )

                photo["download_status"] = "failed"

    return photos


async def main():

    print("=" * 70)
    print("Expedia Creator Toolbox Image Crawler")
    print("=" * 70)

    # --------------------------------------------------------------
    # Chrome CDP 연결
    # --------------------------------------------------------------
    async with async_playwright() as p:

        print()
        print("Chrome 9222에 연결하는 중...")

        try:

            browser = await p.chromium.connect_over_cdp(
                CDP_URL
            )

        except Exception as e:

            print()
            print("❌ Chrome 연결 실패")
            print(e)

            print()
            print(
                "Chrome이 다음과 같이 실행되어 있는지 확인하세요:"
            )

            print(
                r'"C:\Program Files\Google\Chrome\Application\chrome.exe" '
                r'--remote-debugging-port=9222 '
                r'--user-data-dir="%LOCALAPPDATA%\Google\Chrome\ExpediaAutomation"'
            )

            return

        print("✓ Chrome 연결 성공")

        # --------------------------------------------------------------
        # Context
        # --------------------------------------------------------------
        contexts = browser.contexts

        if not contexts:

            print(
                "❌ Chrome context를 찾지 못했습니다."
            )

            return

        context = contexts[0]

        # --------------------------------------------------------------
        # 탭 목록
        # --------------------------------------------------------------
        pages = context.pages

        print()
        print("현재 열린 탭:")

        for i, p_page in enumerate(pages):

            try:
                title = await p_page.title()
            except:
                title = ""

            print(
                f"[{i}] {title} | {p_page.url}"
            )

        if not pages:

            print(
                "❌ 열린 탭이 없습니다."
            )

            return

        # --------------------------------------------------------------
        # 탭 선택
        # --------------------------------------------------------------
        while True:

            choice = input(
                "\nExpedia Creator Toolbox가 열린 "
                "탭 번호를 입력하세요: "
            ).strip()

            try:

                page_index = int(choice)

                if 0 <= page_index < len(pages):
                    break

            except ValueError:
                pass

            print("잘못된 번호입니다.")

        page = pages[page_index]

        # --------------------------------------------------------------
        # 현재 페이지
        # --------------------------------------------------------------
        print()
        print("=" * 70)
        print("선택된 페이지")
        print("=" * 70)

        print(f"URL   : {page.url}")
        print(f"TITLE : {await page.title()}")

        # --------------------------------------------------------------
        # 사용자 확인
        # --------------------------------------------------------------
        print()
        print(
            """
Chrome에서 Expedia Creator Toolbox의
'Select a photo' 화면까지 이동했는지 확인하세요.

현재 화면에 다음과 같은 화면이 보여야 합니다.

    Select a photo

    [사진] [사진]
    [사진] [사진]
    ...

    Showing photos 1-10

    <  >

준비되었다면 Enter를 누르세요.
"""
        )

        await asyncio.to_thread(input)

        # --------------------------------------------------------------
        # 호텔명
        # --------------------------------------------------------------
        hotel_name = input(
            "\n호텔명을 입력하세요: "
        ).strip()

        if not hotel_name:
            hotel_name = HOTEL_NAME

        hotel_name = make_safe_filename(
            hotel_name
        )

        hotel_dir = OUTPUT_DIR / hotel_name

        hotel_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        # --------------------------------------------------------------
        # 모든 사진 URL 수집
        # --------------------------------------------------------------
        photos = await collect_all_photos(
            page
        )

        print()
        print("=" * 70)
        print("사진 URL 수집 완료")
        print("=" * 70)

        print(
            f"총 {len(photos)}개의 사진을 발견했습니다."
        )

        # --------------------------------------------------------------
        # metadata 저장
        # --------------------------------------------------------------
        metadata_path = (
            hotel_dir / "metadata.json"
        )

        metadata = {
            "hotel_name": hotel_name,
            "source": "Expedia Creator Toolbox",
            "source_url": page.url,
            "total_images": len(photos),
            "photos": photos,
        }

        metadata_path.write_text(
            json.dumps(
                metadata,
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

        print(
            f"✓ metadata 저장: {metadata_path}"
        )

        # --------------------------------------------------------------
        # 다운로드 여부
        # --------------------------------------------------------------
        answer = input(
            "\n수집한 이미지를 실제로 다운로드할까요? "
            "(y/n): "
        ).strip().lower()

        if answer == "y":

            await download_images(
                photos,
                hotel_dir,
            )

            # 다운로드 결과 다시 저장
            metadata["photos"] = photos

            metadata_path.write_text(
                json.dumps(
                    metadata,
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )

        # --------------------------------------------------------------
        # 완료
        # --------------------------------------------------------------
        print()
        print("=" * 70)
        print("완료")
        print("=" * 70)

        print(
            f"""
호텔: {hotel_name}
사진: {len(photos)}개

폴더:
{hotel_dir}

metadata:
{metadata_path}

이미지:
{hotel_dir / "images"}

Chrome은 종료하지 않습니다.
"""
        )

        await asyncio.to_thread(
            input,
            "Enter를 누르면 프로그램을 종료합니다."
        )

        # 중요:
        # browser.close()를 호출하지 않는다.
        # 사용자가 실행한 Chrome을 그대로 유지한다.


if __name__ == "__main__":
    asyncio.run(main())