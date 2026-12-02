// 키 없이 쓰는 Google 지도 임베드 + 공식 URL 스킴 링크
export function MapEmbed({ lat, lng, name }: { lat: number; lng: number; name: string }) {
  const q = `${lat},${lng}`;
  return (
    <div className="map">
      <iframe title={`${name} 위치 지도`} src={`https://maps.google.com/maps?q=${q}&z=15&output=embed&hl=ko`} loading="lazy" referrerPolicy="no-referrer-when-downgrade" allowFullScreen />
      <a className="btn ghost map-link" href={`https://www.google.com/maps/search/?api=1&query=${q}`} target="_blank" rel="noopener noreferrer">Google 지도에서 열기</a>
    </div>
  );
}
