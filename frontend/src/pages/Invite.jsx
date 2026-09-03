import React, { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import QRCode from "qrcode";
import { Crown, Sparkles as SparklesIcon, Download, ArrowLeft, Heart } from "lucide-react";
import Sparkles from "../components/Sparkles";
import LangToggle from "../components/LangToggle";
import { toJpeg } from "../lib/htmlToImage";
import { fileUrl, getEventConfig, getKingdomInfo } from "../lib/api";
import { useLang, t } from "../lib/i18n";
import { formatEventDate, formatEventTime } from "../lib/director";

const TE = { fontFamily: "'Tiro Telugu','Noto Serif Telugu','Yatra One','Eczar',serif" };

export default function Invite() {
  const lang = useLang();
  const posterRef = useRef(null);
  const [info, setInfo] = useState({ princess_name: "Anagha", princess_image: null });
  const [qrDataUrl, setQrDataUrl] = useState("");
  const [downloading, setDownloading] = useState(false);
  const [startIso, setStartIso] = useState(null);

  useEffect(() => {
    getKingdomInfo().then(setInfo).catch(() => {});
    getEventConfig().then((c) => setStartIso(c.start)).catch(() => {});
  }, []);

  // Generate QR encoding the current origin (so the invitation always points
  // to wherever the kingdom is hosted — preview URL today, custom domain tomorrow)
  useEffect(() => {
    const url = typeof window !== "undefined" ? window.location.origin + "/scan" : "";
    if (!url) return;
    QRCode.toDataURL(url, {
      errorCorrectionLevel: "H",
      margin: 1,
      width: 360,
      color: { dark: "#4A1635", light: "#FFFFFF" },
    }).then(setQrDataUrl).catch(() => {});
  }, []);

  const princessSrc = info.princess_image ? fileUrl(info.princess_image) : null;

  const download = async () => {
    if (!posterRef.current) return;
    setDownloading(true);
    try {
      const dataUrl = await toJpeg(posterRef.current, {
        pixelRatio: 2,
        cacheBust: true,
        quality: 0.95,
        backgroundColor: "#fff0f5",
      });
      const a = document.createElement("a");
      a.href = dataUrl;
      a.download = "anagha-birthday-invitation.jpg";
      a.click();
    } catch (e) {
      alert("Could not export poster: " + e.message);
    } finally {
      setDownloading(false);
    }
  };

  return (
    <div
      className="relative min-h-screen px-6 sm:px-12 py-10"
      style={{
        background:
          "linear-gradient(160deg, #fff0f5 0%, #fce7f3 40%, #ffe1ed 100%)",
      }}
    >
      <Sparkles count={26} />

      <header className="relative max-w-6xl mx-auto flex items-center justify-between mb-6">
        <Link to="/" className="flex items-center gap-2 label-eyebrow text-ink-soft hover:text-plum">
          <ArrowLeft size={14} /> {t("back", lang)}
        </Link>
        <div className="flex items-center gap-2">
          <button
            onClick={download}
            disabled={downloading}
            className="btn-royal text-sm py-2 px-4"
            data-testid="invite-download-btn"
          >
            <Download size={14} /> {downloading ? "Preparing…" : (lang === "te" ? "JPG డౌన్‌లోడ్" : "Download JPG")}
          </button>
          <LangToggle />
        </div>
      </header>

      <p className="text-center label-eyebrow text-ink-soft mb-3" style={TE}>
        {lang === "te" ? "ఆహ్వాన పత్రిక" : "Royal Invitation"}
      </p>

      {/* Poster — designed at 1200×1600 logical pixels for crisp 2400×3200 export */}
      <div className="flex justify-center">
        <div
          ref={posterRef}
          data-testid="invite-poster"
          className="relative overflow-hidden shadow-2xl"
          style={{
            width: 1200,
            height: 1600,
            transform: "scale(min(0.55, 90vw / 1200, 90vh / 1600))",
            transformOrigin: "top center",
            background:
              "radial-gradient(ellipse at 50% 30%, #fff1f6 0%, #fbcfe8 45%, #f5b5d5 100%)",
            border: "14px solid #D4AF37",
            borderRadius: 32,
            boxShadow:
              "0 30px 80px rgba(74,22,53,0.35), inset 0 0 60px rgba(212,175,55,0.25)",
          }}
        >
          {/* Inner gold border */}
          <div
            className="absolute pointer-events-none"
            style={{
              inset: 22,
              border: "2px solid rgba(139,106,26,0.55)",
              borderRadius: 20,
            }}
          />
          {/* Decorative gold corner ornaments */}
          {["tl", "tr", "bl", "br"].map((c) => (
            <svg
              key={c}
              width="160"
              height="160"
              viewBox="0 0 100 100"
              className="absolute"
              style={{
                top: c.startsWith("t") ? 28 : "auto",
                bottom: c.startsWith("b") ? 28 : "auto",
                left: c.endsWith("l") ? 28 : "auto",
                right: c.endsWith("r") ? 28 : "auto",
                transform: `scale(${c.endsWith("r") ? -1 : 1}, ${c.startsWith("b") ? -1 : 1})`,
              }}
            >
              <g stroke="#B38728" strokeWidth="1.2" fill="none" opacity="0.85">
                <path d="M 10 10 Q 30 10 30 30 Q 30 14 14 14" />
                <path d="M 10 10 L 10 36 M 10 10 L 36 10" />
                <circle cx="22" cy="22" r="3" fill="#D4AF37" />
                <path d="M 38 14 Q 50 10 60 18" />
                <path d="M 14 38 Q 10 50 18 60" />
              </g>
            </svg>
          ))}

          {/* Floating sparkles */}
          {Array.from({ length: 30 }).map((_, i) => {
            const x = (i * 137) % 1200;
            const y = (i * 211) % 1600;
            const s = 6 + ((i * 7) % 10);
            return (
              <span
                key={i}
                className="absolute rounded-full"
                style={{
                  left: x, top: y, width: s, height: s,
                  background: "radial-gradient(circle, #FCF6BA, #D4AF37 60%, transparent 75%)",
                  opacity: 0.5,
                }}
              />
            );
          })}

          {/* Header crown + eyebrow */}
          <div className="absolute top-12 left-0 right-0 flex flex-col items-center">
            <Crown size={56} className="text-[#B38728] drop-shadow" />
            <p
              className="label-eyebrow mt-3 tracking-[0.4em] text-plum-deep/70"
              style={TE}
            >
              {lang === "te" ? "మా చిన్నారి యువరాణి" : "Our Little Princess"}
            </p>
          </div>

          {/* Princess portrait + age badge */}
          <div className="absolute left-1/2 -translate-x-1/2" style={{ top: 200 }}>
            <div className="relative">
              <div
                className="absolute -inset-8 rounded-full blur-3xl"
                style={{ background: "radial-gradient(circle, #FCF6BA, transparent 70%)", opacity: 0.6 }}
              />
              {princessSrc ? (
                <div
                  className="relative rounded-full overflow-hidden"
                  style={{
                    width: 480, height: 480,
                    border: "10px solid #FCF6BA",
                    outline: "4px solid #D4AF37",
                    outlineOffset: "-14px",
                    boxShadow: "0 30px 80px rgba(74,22,53,0.35)",
                  }}
                >
                  <img src={princessSrc} alt="Princess Anagha" className="w-full h-full object-cover" crossOrigin="anonymous" />
                </div>
              ) : (
                <div
                  className="rounded-full"
                  style={{ width: 480, height: 480, background: "#FFC4D6", border: "10px solid #FCF6BA" }}
                />
              )}
              {/* Age "1" badge */}
              <div
                className="absolute"
                style={{
                  right: -10, bottom: -10,
                  width: 150, height: 150,
                  borderRadius: 28,
                  background: "linear-gradient(160deg, #FCF6BA, #D4AF37 60%, #B38728)",
                  boxShadow: "0 18px 40px rgba(212,175,55,0.55)",
                  display: "grid", placeItems: "center",
                  transform: "rotate(6deg)",
                  border: "3px solid #6e4a16",
                }}
              >
                <span style={{ fontFamily: "'Cormorant Garamond',serif", fontSize: 120, fontWeight: 700, color: "#4A1635", lineHeight: 1 }}>1</span>
              </div>
            </div>
          </div>

          {/* Ornate gold divider scroll */}
          <svg
            className="absolute left-1/2 -translate-x-1/2"
            style={{ top: 695 }}
            width="600" height="22" viewBox="0 0 600 22"
          >
            <line x1="40" y1="11" x2="260" y2="11" stroke="#B38728" strokeWidth="1.5" />
            <line x1="340" y1="11" x2="560" y2="11" stroke="#B38728" strokeWidth="1.5" />
            <g transform="translate(300 11)">
              <circle r="9" fill="#FCF6BA" stroke="#B38728" strokeWidth="1.2" />
              <path d="M -4 0 L 0 -5 L 4 0 L 0 5 Z" fill="#B38728" />
            </g>
            <circle cx="40" cy="11" r="3" fill="#D4AF37" />
            <circle cx="560" cy="11" r="3" fill="#D4AF37" />
          </svg>

          {/* Name + greeting */}
          <div className="absolute left-0 right-0 text-center" style={{ top: 730 }}>
            <p className="font-script text-plum-deep" style={{ ...TE, fontSize: 50 }}>
              {lang === "te" ? "మీకు ఆహ్వానం" : "You're Invited"}
            </p>
            <h1
              className="font-display"
              style={{
                ...TE,
                fontSize: 130,
                fontWeight: 700,
                lineHeight: 1,
                marginTop: 6,
                background: "linear-gradient(180deg, #B38728 0%, #4A1635 100%)",
                WebkitBackgroundClip: "text",
                backgroundClip: "text",
                color: "transparent",
              }}
            >
              {lang === "te" ? "అనఘ" : "Anagha"}
            </h1>
            <p className="font-script text-plum" style={{ ...TE, fontSize: 42, marginTop: 4 }}>
              {lang === "te" ? "మొదటి పుట్టినరోజు వేడుక" : "First Birthday Celebration"}
            </p>
          </div>

          {/* Date / Time pill */}
          <div className="absolute left-1/2 -translate-x-1/2" style={{ top: 1020 }}>
            <div
              style={{
                background: "rgba(255,255,255,0.92)",
                border: "3px solid #D4AF37",
                borderRadius: 999,
                padding: "22px 56px",
                display: "flex",
                alignItems: "center",
                gap: 28,
                boxShadow: "0 12px 40px rgba(74,22,53,0.18)",
              }}
            >
              <div style={{ textAlign: "center" }}>
                <p className="label-eyebrow text-plum-deep" style={TE}>
                  {lang === "te" ? "తేదీ" : "Date"}
                </p>
                <p className="font-display text-plum-deep" style={{ ...TE, fontSize: 40, fontWeight: 700, lineHeight: 1.05 }}>
                  {formatEventDate(startIso, lang)}
                </p>
              </div>
              <span style={{ width: 1, height: 50, background: "#D4AF37" }} />
              <div style={{ textAlign: "center" }}>
                <p className="label-eyebrow text-plum-deep" style={TE}>
                  {lang === "te" ? "సమయం" : "Time"}
                </p>
                <p className="font-display text-plum-deep" style={{ ...TE, fontSize: 40, fontWeight: 700, lineHeight: 1.05 }}>
                  {formatEventTime(startIso, lang)}
                </p>
              </div>
            </div>
          </div>

          {/* Royal message */}
          <div className="absolute left-0 right-0 text-center px-24" style={{ top: 1175 }}>
            <p
              className="font-display italic text-plum-deep"
              style={{ ...TE, fontSize: 28, lineHeight: 1.5 }}
            >
              {lang === "te"
                ? "మీ ప్రేమతో, ఆశీర్వాదాలతో, నా చిన్ని రాజ్యానికి వచ్చి ఈ ప్రత్యేక రోజును మరువలేని జ్ఞాపకంగా మార్చండి."
                : "With your love and blessings, please join my little kingdom and make this special day an unforgettable memory."}
            </p>
            <p className="font-script text-plum mt-3" style={{ ...TE, fontSize: 36 }}>
              — {lang === "te" ? "ప్రేమతో, యువరాణి అనఘ ✦" : "With Love, Princess Anagha ✦"}
            </p>
          </div>

          {/* QR code block */}
          <div className="absolute left-1/2 -translate-x-1/2 flex items-center gap-7" style={{ bottom: 70 }}>
            <div
              style={{
                background: "#fff",
                padding: 12,
                borderRadius: 18,
                border: "3px solid #D4AF37",
                boxShadow: "0 16px 40px rgba(74,22,53,0.2)",
              }}
            >
              {qrDataUrl
                ? <img src={qrDataUrl} alt="QR to Anagha's Kingdom" width={220} height={220} crossOrigin="anonymous" />
                : <div style={{ width: 220, height: 220, background: "#f0f0f0" }} />
              }
            </div>
            <div style={{ textAlign: "left" }}>
              <p className="label-eyebrow text-plum-deep" style={TE}>
                {lang === "te" ? "QR స్కాన్ చేయండి" : "Scan to enter the kingdom"}
              </p>
              <p
                className="font-display text-plum-deep"
                style={{ ...TE, fontSize: 28, fontWeight: 600, marginTop: 6, maxWidth: 360, lineHeight: 1.2 }}
              >
                {lang === "te"
                  ? "మీ ఫోటో అప్‌లోడ్ చేయండి · అనఘతో నృత్యం చేయండి"
                  : "Upload your selfie · Dance with Anagha"}
              </p>
              <div className="flex items-center gap-2 mt-3">
                <Heart size={16} className="text-[#C45A8A]" fill="#FFC4D6" />
                <p className="font-script text-plum" style={{ ...TE, fontSize: 24 }}>
                  {lang === "te" ? "అనఘ రాజ్యం" : "Anagha's Kingdom"}
                </p>
                <SparklesIcon size={16} className="text-[#D4AF37]" />
              </div>
            </div>
          </div>
        </div>
      </div>

      <p className="text-center label-eyebrow text-ink-soft mt-4 max-w-xl mx-auto" style={TE}>
        {lang === "te"
          ? "QR ఈ పేజీ హోస్ట్ చేయబడిన URL ను సూచిస్తుంది — మీరు మీ స్వంత డొమైన్‌లో హోస్ట్ చేసినా QR అక్కడికే తీసుకువెళ్తుంది."
          : "The QR encodes this site's current URL — host on your own domain and the QR updates automatically."}
      </p>
    </div>
  );
}
