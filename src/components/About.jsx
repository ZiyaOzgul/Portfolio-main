import { styles } from "../styles";

const About = () => (
  <section
    id="about"
    aria-labelledby="about-title"
    className="bg-white-100 text-primary"
  >
    <div
      className={`${styles.paddingX} mx-auto grid max-w-[90rem] gap-x-12 gap-y-8 py-20 lg:grid-cols-[7fr_4fr] lg:items-end lg:py-28`}
    >
      <h2
        id="about-title"
        className="text-balance text-statement font-extrabold [font-stretch:75%]"
      >
        I build AI-native products and take them from architecture to
        release.
      </h2>
      <div className="max-w-[46ch] space-y-4 text-lg leading-snug">
        <p>
          I am a computer engineer with 3+ years of experience in React Native
          and TypeScript. In 2026 I built a legal assistant for Turkish lawyers,
          an AI writing app, a 3D anatomy atlas and a till system for a cafe.
        </p>
        <p className="font-bold">
          Open to remote work with international teams.
        </p>
      </div>
    </div>
  </section>
);

export default About;
