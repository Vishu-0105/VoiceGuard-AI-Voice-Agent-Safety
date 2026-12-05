/** Original VoiceGuard mark: a shield (trust) carrying a voice waveform. Not derived from any third-party logo. */
export function LogoMark({ size = 34 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 34 34" role="img" aria-label="VoiceGuard logo">
      <rect width="34" height="34" rx="9" fill="#151D2B" />
      <path d="M17 6l9 3.4v7c0 5.3-3.6 9.3-9 11.9-5.4-2.6-9-6.6-9-11.9v-7z" fill="#F15B45" />
      <path d="M11.8 17h2.2l1.6-4.2 3 8.4 1.6-4.2h2" fill="none" stroke="#fff" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function Wordmark() {
  return (
    <div className="flex items-center gap-2.5">
      <LogoMark />
      <div className="leading-none">
        <div className="text-[19px] font-bold tracking-tight text-ink">VoiceGuard</div>
        <div className="mt-1 text-[10.5px] font-medium text-ink-400">Safety, Designed for Trust.</div>
      </div>
    </div>
  );
}
