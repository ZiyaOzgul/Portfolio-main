// Throwaway comparison page for choosing the site's theme. Not part of the build.
import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import AvatarCanvas from "../../src/components/canvas/Avatar";
import shapely from "../../src/assets/shapely.png";
import nixara from "../../src/assets/nixara.png";
import artvicco from "../../src/assets/art1.png";
import forecast from "../../src/assets/forecast-1.png";
import recipe from "../../src/assets/Recipe-1.png";

const THEMES = [
  { id: "studio", label: "1 Studio" },
  { id: "lining", label: "2 Lining" },
  { id: "desk", label: "3 Desk" },
];

const PROJECTS = [
  { name: "Shapely", text: "Rewrites, summarizes and restyles text with AI, in 5 languages.", image: shapely, href: "https://github.com/ZiyaOzgul/Shapely" },
  { name: "Nixara", text: "Astrology app with natal charts, palm reading and daily insights.", image: nixara, href: "https://github.com/ZiyaOzgul" },
  { name: "Artvicco", text: "E-commerce site, front end and back end.", image: artvicco, href: "https://github.com/ZiyaOzgul/Artvicoo" },
];

const Nav = () => (
  <header className="nav">
    <a className="brand" href="#top">Ziya Özgül</a>
    <nav>
      <a href="#work">Work</a>
      <a href="/cv">CV</a>
      <a href="/#contact">Contact</a>
    </nav>
  </header>
);

const Actions = () => (
  <div className="actions">
    <a className="btn main" href="#work">See my work</a>
    <a className="btn" href="/cv">Read my CV</a>
  </div>
);

const LEAD = "I build mobile apps, web apps and the servers behind them.";

const Studio = () => (
  <section className="hero">
    <h1 aria-label="Ziya Özgül">
      <span className="w1">Ziya</span> <span className="w2">Özgül</span>
    </h1>
    <div className="avatar"><AvatarCanvas /></div>
    <div className="copy">
      <p className="role">Full stack and mobile developer</p>
      <p className="lead">{LEAD}</p>
    </div>
    <Actions />
  </section>
);

const Lining = () => (
  <section className="hero">
    <div className="copy">
      <h1>Hi, I’m Ziya.</h1>
      <p className="lead">{LEAD}</p>
      <Actions />
      <p className="role">Full stack and mobile developer</p>
    </div>
    <div className="panel">
      <svg className="stitch" preserveAspectRatio="none" viewBox="0 0 10 100" aria-hidden="true">
        <line x1="5" y1="0" x2="5" y2="100" vectorEffect="non-scaling-stroke" />
      </svg>
      <div className="avatar"><AvatarCanvas /></div>
    </div>
  </section>
);

const Desk = () => (
  <section className="hero">
    <div className="copy">
      <h1>Hi, I’m Ziya. {LEAD}</h1>
      <Actions />
    </div>
    <div className="stage">
      <a className="shot s1" href={PROJECTS[0].href}><img src={shapely} alt="Shapely web app" /><span>Shapely</span></a>
      <a className="shot s2" href={PROJECTS[1].href}><img src={nixara} alt="Nixara web page" /><span>Nixara</span></a>
      <a className="shot phone s3" href="https://github.com/ZiyaOzgul/Native-Weather-App"><img src={forecast} alt="Forecast mobile app" /><span>Forecast</span></a>
      <a className="shot phone s4" href="https://github.com/ZiyaOzgul/Native-Recipe-App"><img src={recipe} alt="Recipe mobile app" /><span>Recipes</span></a>
      <div className="avatar"><AvatarCanvas /></div>
    </div>
  </section>
);

const HEROES = { studio: Studio, lining: Lining, desk: Desk };

const Work = () => (
  <section className="work" id="work">
    <h2>Selected work</h2>
    <ul>
      {PROJECTS.map((p) => (
        <li key={p.name}>
          <a href={p.href}>
            <img src={p.image} alt="" />
            <h3>{p.name}</h3>
            <p>{p.text}</p>
          </a>
        </li>
      ))}
    </ul>
  </section>
);

const read = () => {
  const id = new URLSearchParams(window.location.search).get("t");
  return THEMES.some((t) => t.id === id) ? id : "studio";
};

const App = () => {
  const [theme, setTheme] = useState(read);
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    window.history.replaceState(null, "", `?t=${theme}`);
    window.scrollTo(0, 0);
  }, [theme]);
  const Hero = HEROES[theme];

  return (
    <>
      <main id="top" key={theme}>
        <Nav />
        <Hero />
        <Work />
      </main>
      <div className="switch" role="group" aria-label="Theme">
        {THEMES.map((t) => (
          <button key={t.id} type="button" aria-pressed={t.id === theme} onClick={() => setTheme(t.id)}>{t.label}</button>
        ))}
      </div>
    </>
  );
};

createRoot(document.getElementById("root")).render(<App />);
