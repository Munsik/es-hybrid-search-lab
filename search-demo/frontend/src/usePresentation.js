import { useEffect, useState } from 'react';

export function usePresentation() {
  const [active,setActive] = useState(false);
  useEffect(()=>{
    function sync() { if (!document.fullscreenElement) setActive(false); }
    function key(e) { if (e.key==='Escape') setActive(false); }
    document.addEventListener('fullscreenchange',sync);
    document.addEventListener('keydown',key);
    return ()=>{
      document.removeEventListener('fullscreenchange',sync);
      document.removeEventListener('keydown',key);
    };
  },[]);
  async function toggle() {
    setActive(!active);
    try {
      if (active && document.fullscreenElement) await document.exitFullscreen();
      else if (!active) await document.documentElement.requestFullscreen?.();
    } catch {
      // Embedded browsers may only support the distraction-free layout.
    }
  }
  return [active,toggle];
}
