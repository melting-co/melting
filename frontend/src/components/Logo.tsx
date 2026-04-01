interface LogoProps {
  className?: string;
  showMark?: boolean;
}

export function Logo({ className = 'h-10', showMark = false }: LogoProps) {
  return (
    <>
      {showMark && (
        <>
          <img
            src="/melting-logomark.png"
            alt=""
            className={`${className} logo-light`}
          />
          <img
            src="/melting-logomark-dark.png"
            alt=""
            className={`${className} logo-dark`}
          />
        </>
      )}
      <img
        src="/melting-wordmark.png"
        alt="Melting"
        className={`${className} logo-light`}
      />
      <img
        src="/melting-wordmark-dark.png"
        alt="Melting"
        className={`${className} logo-dark`}
      />
    </>
  );
}
