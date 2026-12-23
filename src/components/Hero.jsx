import { Link } from "react-router-dom";
import { styles } from "../styles";
import { AvatarCanvas } from "./canvas";

const button =
  "inline-flex min-h-12 flex-1 items-center justify-center whitespace-nowrap rounded-full border-2 px-3 lg:px-5 font-semibold transition-transform duration-200 ease-out hover:-translate-y-0.5 active:translate-y-0";

// --name is the stacked name's size; the character takes the height it leaves (the top sixth of the scene is empty).
// Below lg the text sits in a charcoal band under the character; from lg it stands on the backdrop beside him.
const Hero = () => (
  <section className="relative flex h-[100svh] [--name:min(27vw,15svh)] min-h-[620px] flex-col overflow-hidden bg-accent text-primary">
    <div className="relative min-h-0 flex-1 bg-backdrop">
      <h1 className="absolute inset-x-0 top-[4.5rem] text-center text-name font-extrabold [font-stretch:75%] lg:top-[17svh] lg:flex lg:justify-between lg:px-[3vw] lg:text-name-wide">
        <span className="block motion-safe:animate-step-left">Ziya</span>{" "}
        <span className="block motion-safe:animate-step-right">Özgül</span>
      </h1>
      <div className="absolute bottom-0 left-1/2 aspect-square h-[min(calc(1.19*(100%-4.5rem-1.58*var(--name))),112vw)] -translate-x-1/2 lg:h-[min(84svh,58vw)]">
        <AvatarCanvas />
      </div>
    </div>

    <div
      className={`${styles.paddingX} bg-primary pb-6 pt-5 text-white-100 lg:contents lg:text-primary`}
    >
      <div className="lg:absolute lg:bottom-16 lg:left-16 lg:w-[min(20rem,22vw)]">
        <p className="text-xl font-bold leading-tight">
          AI engineer
        </p>
        <p className="mt-1.5">
          I build AI-native apps for phones and the web.
        </p>
      </div>
      <div className="mt-4 flex gap-3 lg:absolute lg:bottom-16 lg:right-16 lg:mt-0 lg:flex-col">
        <a
          href="#work"
          className={`${button} border-accent bg-accent text-primary lg:border-primary lg:bg-primary lg:text-white-100`}
        >
          See my work
        </a>
        <Link to="/cv" className={`${button} border-current`}>
          Read my CV
        </Link>
      </div>
    </div>
  </section>
);

export default Hero;
