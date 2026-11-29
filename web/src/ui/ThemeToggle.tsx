import { Moon, Sun } from "lucide-react";
import { useEffect, useState } from "react";

const KEY = "plumbline-theme";
const systemDark = () => matchMedia("(prefers-color-scheme: dark)").matches;
const current = (): "light" | "dark" => {
  const t = document.documentElement.dataset.theme;
  return t === "light" || t === "dark" ? t : systemDark() ? "dark" : "light";
};

/** Sun/moon glass switch. Follows the system until the viewer picks; the pick is kept in this browser. */
export function ThemeToggle() {
  const [theme, setTheme] = useState(current);
  useEffect(() => {
    const mq = matchMedia("(prefers-color-scheme: dark)");
    const follow = () => { if (!document.documentElement.dataset.theme) setTheme(current()); };
    mq.addEventListener("change", follow);
    return () => mq.removeEventListener("change", follow);
  }, []);

  function flip() {
    const next = theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem(KEY, next); } catch { /* private window: the choice lasts this visit only */ }
    setTheme(next);
  }

  return (
    <button type="button" className="theme-toggle glass" onClick={flip} aria-label={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}>
      {theme === "dark" ? <Sun size={20} aria-hidden="true" /> : <Moon size={20} aria-hidden="true" />}
    </button>
  );
}
