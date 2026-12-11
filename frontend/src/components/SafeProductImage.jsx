import { useEffect, useState } from "react";
import { Tag } from "lucide-react";

export default function SafeProductImage({
  src,
  alt,
  fallbackLabel = "Product",
  className = "h-full w-full object-contain p-2",
}) {
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    setFailed(false);
  }, [src]);

  if (!src || failed) {
    return (
      <div className="flex h-full w-full flex-col items-center justify-center bg-gradient-to-br from-[#E8EFE9]/70 to-[#FAF8F5] text-[#075B46]/45">
        <Tag className="h-8 w-8" />
        <span className="mt-1.5 px-2 text-center text-xs font-medium text-stone-500 line-clamp-1">
          {fallbackLabel}
        </span>
      </div>
    );
  }

  return (
    <img
      src={src}
      alt={alt || fallbackLabel}
      onError={() => setFailed(true)}
      className={className}
      loading="lazy"
    />
  );
}
