/** The LG mark: folded ribbons, drawn as shapes so it stays sharp at every size. */
export default function Logo({ className = '' }: { className?: string }) {
  return (
    <svg viewBox="84 88 686 572" aria-hidden="true" className={className}>
      <defs>
        <linearGradient id="lg-down" x1="0" y1="0" x2="0" y2="1"><stop stopColor="#a5103f" /><stop offset="1" stopColor="#5d0225" /></linearGradient>
        <linearGradient id="lg-foot"><stop stopColor="#e1597d" /><stop offset="1" stopColor="#f98ba6" /></linearGradient>
        <linearGradient id="lg-leg" x1="0" y1="0" x2="1" y2="1"><stop offset=".15" stopColor="#670126" /><stop offset=".6" stopColor="#b82d56" /><stop offset="1" stopColor="#f98ba6" /></linearGradient>
      </defs>
      <path d="M88 180 222 92V456L95 576H88z" fill="url(#lg-down)" />
      <path d="M432 465 654 655H440L332 560z" fill="url(#lg-leg)" />
      <path d="M222 455H428L297 576H95z" fill="url(#lg-foot)" />
      <path d="M297 382 472 233V340L297 452z" fill="#f98ba6" />
      <path d="M297 452 432 367V455z" fill="#932145" />
      <path d="M472 233H766L650 342H472z" fill="#b8355d" />
      <path d="M484 393H762V553L650 652 640 640V492H578z" fill="url(#lg-down)" />
    </svg>
  )
}
