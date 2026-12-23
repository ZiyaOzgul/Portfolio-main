import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { styles } from "../styles";
import { navLinks } from "../constants";

const link =
  "py-3 underline-offset-[6px] decoration-2 hover:underline focus-visible:underline";

const Navbar = () => {
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 40);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <nav
      aria-label="Main"
      className={`${styles.paddingX} fixed inset-x-0 top-0 z-20 flex items-center justify-between py-1 text-sm font-semibold transition-colors duration-300 sm:text-base ${
        scrolled ? "bg-primary text-white-100" : "text-primary"
      }`}
    >
      <Link to="/" onClick={() => window.scrollTo(0, 0)} className={link}>
        Ziya Özgül
      </Link>
      <div className="flex gap-3.5 sm:gap-8">
        {navLinks.map(({ id, title }) =>
          id === "cv" ? (
            <Link key={id} to="/cv" className={link}>
              {title}
            </Link>
          ) : (
            <a key={id} href={`/#${id}`} className={link}>
              {title}
            </a>
          ),
        )}
      </div>
    </nav>
  );
};

export default Navbar;
