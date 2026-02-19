import { useEffect, useRef, RefObject } from 'react';

/**
 * Hook that enables horizontal scrolling with mouse wheel on a container.
 * When the mouse is over the container, vertical wheel events are converted
 * to horizontal scroll.
 */
export function useHorizontalScroll<T extends HTMLElement>(): RefObject<T | null> {
  const ref = useRef<T>(null);

  useEffect(() => {
    const element = ref.current;
    if (!element) return;

    const handleWheel = (e: WheelEvent) => {
      // Only handle vertical scrolls (deltaY)
      if (Math.abs(e.deltaY) <= Math.abs(e.deltaX)) return;

      // Check if there's horizontal overflow
      const hasHorizontalOverflow = element.scrollWidth > element.clientWidth;
      if (!hasHorizontalOverflow) return;

      // Prevent default vertical scroll and scroll horizontally instead
      e.preventDefault();
      element.scrollLeft += e.deltaY;
    };

    element.addEventListener('wheel', handleWheel, { passive: false });

    return () => {
      element.removeEventListener('wheel', handleWheel);
    };
  }, []);

  return ref;
}
