import React from "react";
import { Heart } from "lucide-react";
import ShareButtons from "./ShareButtons";
import { fileUrl } from "../lib/api";

export default function CharacterCard({ guest, large = false, testId, showShare = true }) {
  const src = fileUrl(guest.character_path);
  const title = guest.loving_title || guest.role_title;
  return (
    <div data-testid={testId || `character-card-${guest.id}`} className={`magical-card ${large ? "p-3" : "p-2.5"}`}>
      <div className="relative overflow-hidden bg-blush" style={{ borderRadius: "26px 26px 14px 14px" }}>
        {src ? (
          <img src={src} alt={guest.name} className="w-full aspect-square object-cover" loading="lazy" />
        ) : (
          <div className="w-full aspect-square grid place-items-center text-ink-soft text-sm">✦ awaiting magic ✦</div>
        )}
        <div className="absolute top-2 right-2 glass rounded-full px-2 py-1 flex items-center gap-1">
          <Heart size={11} className="text-[#C45A8A]" fill="#FFC4D6" />
          <span className="text-[10px] tracking-[0.18em] uppercase text-plum font-medium truncate max-w-[140px]">{title}</span>
        </div>
      </div>
      <div className="pt-3 pb-2 px-2 text-center">
        <p className="font-script text-2xl text-plum leading-none">{guest.name}</p>
        <p className="label-eyebrow mt-1 truncate">{title}</p>
        {guest.personal_message && (
          <p
            className="text-xs text-ink-soft mt-2 italic line-clamp-2 leading-snug px-1"
            style={{ fontFamily: "'Noto Sans Telugu',sans-serif" }}
            lang="te"
          >
            &ldquo;{guest.personal_message}&rdquo;
          </p>
        )}
        {showShare && src && (
          <div className="mt-2 flex justify-center">
            <ShareButtons
              compact
              imageUrl={src}
              shareUrl={typeof window !== "undefined" ? window.location.origin + "/gallery" : ""}
              filename={`${guest.name.replace(/\s+/g, "_")}-anagha-hall-of-love.png`}
              title={`${guest.name} — ${title}`}
              text={`${guest.name}, ${title} in Anagha's Hall of Love ✨`}
            />
          </div>
        )}
      </div>
    </div>
  );
}
