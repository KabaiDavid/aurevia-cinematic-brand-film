import styles from './Logo.module.css';

interface MarkProps {
  size?: number;
  className?: string;
}

/**
 * The AUREVIA monogram: an "A" drawn as two machined blades that do not quite
 * meet, held together by a single line of light.
 */
export function Mark({ size = 28, className }: MarkProps) {
  return (
    <svg className={className} width={size} height={size} viewBox="0 0 32 32" fill="none" aria-hidden="true" focusable="false">
      <path d="M2.5 30 L13.2 2 H18 L7.3 30 Z" fill="currentColor" />
      <path d="M19.4 9.2 L27.6 30 H22.8 L17 15.3 Z" fill="currentColor" opacity="0.62" />
      <rect x="8.2" y="20.6" width="16.8" height="1.6" fill="var(--logo-light, #3b7bff)" />
    </svg>
  );
}

interface LogoProps {
  compact?: boolean;
  className?: string;
}

export function Logo({ compact = false, className }: LogoProps) {
  return (
    <span className={[styles.logo, className].filter(Boolean).join(' ')}>
      <Mark className={styles.mark} />
      <span className={styles.words}>
        <span className={styles.word}>AUREVIA</span>
        {!compact && <span className={styles.sub}>Development Technologies</span>}
      </span>
    </span>
  );
}
