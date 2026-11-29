/* Marca do MER, gerada de design/marca/logo.svg. Assume a cor do texto ao redor. */
export function Logo({ size = 40, title = "Ministério Estabelecendo o Reino", className }: { size?: number; title?: string; className?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 944 944" role="img" aria-label={title} className={className}>
      <path fill="currentColor" fillRule="evenodd" d="M471.8 4.0 A467.8 467.8 0 1 1 471.8 939.5 A467.8 467.8 0 1 1 471.8 4.0 Z M471.8 56.5 A415.2 415.2 0 1 0 471.8 887.0 A415.2 415.2 0 1 0 471.8 56.5 Z" />
      <path fill="currentColor" d="M473.2 655.2 L713.6 655.2 L724.8 607.2 L225.8 607.2 L232.7 655.2 L473.2 655.2 Z M240.9 574.2 L268.7 572.8 L237.8 402.9 L238.6 402.1 L355.0 480.3 L356.4 479.8 L467.0 360.8 L468.4 360.2 L592.0 480.4 L712.0 400.0 L675.7 574.2 L731.7 574.2 L776.7 309.8 L775.2 306.0 L601.6 418.4 L599.2 417.4 L469.7 290.2 L468.0 290.2 L338.8 416.2 L336.6 416.2 L169.8 304.2 L169.8 318.8 L213.1 574.2 L240.9 574.2 Z" />
    </svg>
  );
}
