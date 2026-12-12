import { useState } from 'react';
import fallbackPhoto from '../assets/fallback-photo.svg';

export default function SmartImage({ src, alt, className = '' }) {
  const [failed, setFailed] = useState(false);

  return (
    <img
      src={failed || !src ? fallbackPhoto : src}
      alt={alt}
      loading="lazy"
      onError={() => setFailed(true)}
      className={className}
    />
  );
}
