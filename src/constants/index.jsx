import physioAtlas from "../assets/projects/physio-atlas.webp";
import physioPart from "../assets/projects/physio-part.webp";
import physioQuiz from "../assets/projects/physio-quiz.webp";
import themis from "../assets/projects/themis.webp";
import nixara from "../assets/projects/nixara.webp";
import shapely from "../assets/projects/shapely.webp";
import artvicco from "../assets/projects/artvicco.webp";
import dashboard from "../assets/projects/dashboard.webp";
import planner from "../assets/projects/planner.webp";
import weather from "../assets/projects/weather.webp";
import pokedexWeb from "../assets/projects/pokedex-web.webp";
import notes from "../assets/projects/notes.webp";
import shop from "../assets/projects/shop.webp";
import forecast from "../assets/projects/forecast.webp";
import recipes from "../assets/projects/recipes.webp";
import todo from "../assets/projects/todo.webp";
import pokedexMobile from "../assets/projects/pokedex-mobile.webp";

export const navLinks = [
  {
    id: "about",
    title: "About",
  },
  {
    id: "work",
    title: "Work",
  },
  {
    id: "cv",
    title: "CV",
  },
  {
    id: "contact",
    title: "Contact",
  },
];

const contact = {
  email: "ziya.d.ozgul@gmail.com",
  phone: "+90 531 254 3189",
  profiles: [
    { label: "LinkedIn", href: "https://www.linkedin.com/in/ziyaozguldeveloper" },
    { label: "GitHub", href: "https://github.com/ZiyaOzgul" },
  ],
};

// Where each one was used is read from the project stacks below, so names must match them.
// `at` adds places that are not in the project list. `colour` is a key of COLOURS in Tech.jsx.
const technologies = [
  {
    title: "AI",
    colour: "marigold",
    items: [{ name: "Claude" }, { name: "OpenAI" }, { name: "pgvector" }, { name: "MCP" }, { name: "Python" }],
  },
  {
    title: "Mobile",
    colour: "charcoal",
    items: [
      { name: "React Native", at: ["Mars Lounge", "BITES"] },
      { name: "Expo", at: ["Mars Lounge"] },
    ],
  },
  {
    title: "3D",
    colour: "light",
    items: [{ name: "Three.js" }, { name: "React Three Fiber" }],
  },
  {
    title: "Web",
    colour: "slate",
    items: [
      { name: "TypeScript", at: ["BITES"] },
      { name: "Next.js", at: ["Mars Lounge", "Freelance work"] },
      { name: "React", at: ["Mars Lounge", "Freelance work"] },
      { name: "Tailwind CSS" },
      { name: "Redux" },
    ],
  },
  {
    title: "Desktop",
    colour: "charcoal",
    items: [{ name: "Electron", at: ["Mars Lounge"] }],
  },
  {
    title: "Data and sign-in",
    colour: "stone",
    items: [
      { name: "Supabase", at: ["Mars Lounge"] },
      { name: "Convex" },
      { name: "Clerk" },
      { name: "MongoDB" },
      { name: "Firebase", at: ["Freelance work"] },
    ],
  },
  {
    title: "Embedded",
    colour: "charcoal",
    items: [{ name: "C", at: ["Takosan Automotive"] }],
  },
];

const alsoUsed = ["JavaScript", "HTML", "CSS", "Node.js", "MySQL", "Git", "GitHub"];

// The only copy of the work history, newest first. The home page shows `summary` on the front of
// a card and `bullets` on the back; /cv shows `bullets` and `tags`. `note` marks work that was not a job.
const experiences = [
  {
    role: "Mobile and 3D Developer",
    company: "Physio",
    note: "personal project",
    date: "2026",
    summary: "A 3D anatomy atlas for phones, with quizzes and timed exams.",
    bullets: [
      "Built an interactive 3D atlas with more than 3,000 anatomical structures in React Native and Three.js",
      "Made every structure selectable, with its Latin name and a description",
      "Added quizzes and timed spot exams on the same 3D models",
      "Localized the app in English and Turkish",
    ],
    tags: ["React Native", "Expo", "TypeScript", "Three.js", "React Three Fiber"],
  },
  {
    role: "Software Developer",
    company: "Mars Lounge",
    note: "point-of-sale system for a cafe",
    date: "2026",
    summary: "One system on Windows, mobile and web, in daily use at the till.",
    bullets: [
      "Built the Windows till app with Electron and React; it keeps working offline and syncs when the connection returns",
      "Built the mobile app in React Native, with separate admin and waiter roles",
      "Built the QR menu and waiter screens for the web in Next.js",
      "Connected all three to one Supabase database with realtime updates",
    ],
    tags: ["Electron", "React", "React Native", "Expo", "Next.js", "Supabase"],
  },
  {
    role: "AI Engineer",
    company: "Themis",
    note: "personal project",
    date: "2026",
    summary: "An AI legal assistant for Turkish lawyers that shows its sources.",
    bullets: [
      "Built the retrieval pipeline (RAG) over nine Turkish codes and 4,307 Court of Cassation decisions with pgvector",
      "Added a citation check that every draft must pass before it is signed",
      "Turned each case into a tree of steps with calculated legal deadlines",
      "Put Claude and OpenAI models behind one interface, with every structured answer validated",
    ],
    tags: ["Next.js", "TypeScript", "Supabase", "pgvector", "OpenAI", "Claude"],
  },
  {
    role: "AI Engineer",
    company: "Shapely",
    note: "personal project",
    date: "2026",
    summary: "An AI writing app that rewrites, summarizes and restyles text.",
    bullets: [
      "Built the mobile app in React Native around GPT-4o",
      "Localized it in 5 languages",
      "Added subscriptions through Adapty",
      "Built the product website in Next.js",
    ],
    tags: ["React Native", "Expo", "Next.js", "TypeScript", "OpenAI"],
  },
  {
    role: "Mobile Application Developer",
    company: "Nixara",
    note: "personal project",
    date: "2024 – Present",
    summary: "Designed, built and published Nixara on Google Play end to end, from architecture to release.",
    bullets: [
      "Designed and published a cross-platform app end-to-end: architecture → implementation → Google Play deployment",
      "Built scalable folder structure and reusable component-based UI architecture in TypeScript",
      "Integrated Clerk for secure authentication and account management",
      "Developed backend workflows and real-time database operations using Convex",
      "Applied responsive mobile UI patterns with NativeWind (Tailwind CSS for React Native)",
    ],
    tags: [
      "React Native",
      "TypeScript",
      "Clerk",
      "Convex",
      "NativeWind",
      "Expo",
    ],
    link: "https://play.google.com/store/apps/details?id=com.anonymous.horoscope",
  },
  {
    role: "Mobile Developer",
    company: "BITES Defence & Aerospace",
    date: "2023 – 2024",
    summary: "Built a custom video playback module in React Native for a media-heavy internal app.",
    bullets: [
      "Built a custom video playback module from scratch in React Native for a media-heavy internal application",
      "Implemented media controls, playback state handling, and modular UI components with performance in mind",
      "Integrated WebView rendering for dynamic embedded content within the mobile app",
      "Collaborated with cross-functional team on performance-aware mobile component design",
    ],
    tags: ["React Native", "TypeScript", "WebView"],
  },
  {
    role: "Embedded Software Engineer",
    company: "Takosan Automotive",
    date: "2022 – 2023",
    summary: "Wrote embedded C for automotive cluster displays, including indicator control and motor driving.",
    bullets: [
      "Developed embedded software in C for automotive cluster display systems",
      "Implemented indicator control logic and motor driving modules",
      "Performed hardware–software integration testing and debugging",
    ],
    tags: ["Embedded C", "Microcontrollers", "Automotive Systems"],
  },
  {
    role: "Freelance Web Developer",
    company: "Independent",
    date: "2021 – 2022",
    summary: "Developed React and Next.js web apps for multiple clients, with MongoDB and Firebase behind them.",
    bullets: [
      "Developed web applications for multiple clients using React and Next.js",
      "Built modern, responsive UIs with Tailwind CSS including animations and interactive elements",
      "Integrated MongoDB and Firebase for data management and backend services",
    ],
    tags: [
      "React",
      "Next.js",
      "Tailwind CSS",
      "MongoDB",
      "Firebase",
    ],
  },
  {
    role: "Web Development Intern",
    company: "Kaftek Mühendislik Ltd.",
    date: "2021",
    summary: "Worked on Next.js projects and delivered the company's current website.",
    bullets: [
      "Contributed to web projects using Next.js, Tailwind CSS, and MongoDB",
      "Developed and delivered the company's current live website",
    ],
    tags: ["Next.js", "Tailwind CSS", "MongoDB", "Firebase"],
  },
];

const education = [
  {
    title: "B.Sc. Computer Engineering",
    place: "Erciyes University",
    date: "2019 – 2024",
  },
  {
    title: "Android App Developer (AAD)",
    place: "Mobile Development Certificate",
    date: "Certified",
  },
];

// The CV's full skill list; the home page shows `technologies` instead.
const skills = [
  {
    title: "AI",
    items: ["Claude", "OpenAI", "RAG", "MCP", "pgvector", "Structured outputs"],
  },
  { title: "Mobile", items: ["React Native", "Expo", "NativeWind", "Flutter"] },
  {
    title: "Web",
    items: ["React", "Next.js", "TypeScript", "Tailwind CSS", "Redux Toolkit", "REST API"],
  },
  {
    title: "3D and desktop",
    items: ["Three.js", "React Three Fiber", "Electron"],
  },
  {
    title: "Backend",
    items: ["Supabase", "Convex", "Clerk", "Firebase", "MongoDB"],
  },
  {
    title: "Tools",
    items: ["Git", "GitHub", "Postman", "Cypress", "VS Code", "Agile"],
  },
];

// Shown large; PANELS in Works.jsx says which get the full width.
// Give phone captures as `screens` (the middle one leads), a single web page as `image`, or numbers as `chart`.
// `links` is optional: leave it out rather than point at a private repository.
const featuredProjects = [
  {
    name: "Physio",
    kind: "Mobile app",
    description:
      "A 3D anatomy atlas with more than 3,000 structures. Rotate the body, peel it back layer by layer and tap any part to learn about it, then practise with quizzes and timed spot exams. In English and Turkish.",
    details: [
      "More than 3,000 structures, each one selectable, with its Latin name and a description",
      "The body peels back layer by layer, from muscle to skeleton",
      "Quizzes and timed spot exams run on the same 3D models",
    ],
    stack: ["React Native", "Expo", "TypeScript", "Three.js", "React Three Fiber"],
    screens: [
      { image: physioPart, alt: "Tapped chest muscle with its Latin name and description" },
      { image: physioAtlas, alt: "3D atlas showing the skeleton and muscle layers" },
      { image: physioQuiz, alt: "Quiz question about a highlighted skull bone" },
    ],
    // Required by the licences of the anatomy models visible in the captures.
    credit:
      "3D models: BodyParts3D © DBCLS (CC BY-SA 2.1 JP), Z-Anatomy (CC BY-SA 4.0)",
  },
  {
    name: "Themis",
    kind: "AI web app",
    description:
      "Legal assistant for Turkish lawyers. It maps each case into steps and deadlines, and checks every citation in a draft against statutes and court decisions before it is signed.",
    details: [
      "Searches nine Turkish codes and 4,307 Court of Cassation decisions",
      "Turns a case into a tree of steps with calculated legal deadlines",
      "A draft cannot be signed until every citation in it has been checked",
      "Claude and OpenAI models sit behind one interface",
    ],
    stack: ["Next.js", "TypeScript", "Supabase", "pgvector", "OpenAI", "Claude"],
    image: themis,
    alt: "Themis home page with an example case tree",
  },
  {
    name: "Nixara",
    kind: "Mobile app",
    description:
      "AI-powered astrology app with natal charts, palm reading and personalized daily insights, powered by Claude AI. Published on Google Play.",
    details: [
      "Claude writes the natal chart, palm and daily readings",
      "Accounts and sign-in run on Clerk, live data on Convex",
      "Designed, built and released by me, from architecture to Google Play",
    ],
    stack: ["React Native", "Expo", "TypeScript", "Clerk", "Convex", "Claude"],
    image: nixara,
    alt: "Nixara website with a grid of zodiac signs",
    links: [
      {
        label: "Get it on Google Play",
        href: "https://play.google.com/store/apps/details?id=com.anonymous.horoscope",
      },
    ],
  },
  {
    name: "Turkish Legal RAG",
    kind: "MCP server",
    description:
      "Lets AI assistants such as Claude Code search Turkish statutes and court decisions. It runs on local models, refuses questions its sources cannot answer, and comes with its own benchmark.",
    details: [
      "Combines keyword and vector search, then a second model reorders the results",
      "Refused 96% of 25 trap questions about laws outside its sources",
      "Checks the citations in an answer against the passages it found",
      "Reordering takes 1.3 seconds per search on a CPU, against 6 ms without",
    ],
    stack: ["TypeScript", "Python", "MCP"],
    // Recall@1 per mode, from benchmarks/latest_results.json in the repository
    chart: {
      title: "Right source ranked first",
      note: "75 questions, 654 passages",
      bars: [
        { label: "Vector search", value: 26.7 },
        { label: "Keyword search", value: 48 },
        { label: "Both combined", value: 62.7 },
        { label: "With reordering", value: 68 },
      ],
    },
    links: [
      { label: "View code", href: "https://github.com/ZiyaOzgul/rag-mcp-project" },
    ],
  },
  {
    name: "Shapely",
    kind: "Mobile app and website",
    description:
      "Rewrites, summarizes and restyles any text with GPT-4o. Fully localized in 5 languages, with subscriptions through Adapty.",
    details: [
      "GPT-4o rewrites a text for the platform it is meant for",
      "Works in 5 languages",
      "Subscriptions are handled by Adapty",
      "The product website is built separately in Next.js",
    ],
    stack: ["React Native", "Expo", "Next.js", "TypeScript", "Tailwind CSS", "OpenAI"],
    image: shapely,
    alt: "Shapely website: Transform your words into platform-ready content",
    links: [
      { label: "View code", href: "https://github.com/ZiyaOzgul/Shapely" },
    ],
  },
  {
    name: "Artvicco",
    kind: "E-commerce website",
    description:
      "Online store for Artvicco's wall art. I built both the front end and the back end.",
    details: [
      "Front end in Next.js and TypeScript",
      "Back end on MongoDB",
      "Both sides built by me",
    ],
    stack: ["Next.js", "TypeScript", "MongoDB"],
    image: artvicco,
    alt: "Artvicco store home page with metal wall art",
  },
];

const moreProjects = [
  {
    title: "Web",
    items: [
      {
        name: "Admin Dashboard",
        stack: "Next.js, TypeScript, MongoDB",
        image: dashboard,
        href: "https://github.com/ZiyaOzgul/ui-project",
      },
      {
        name: "Daily Planner",
        stack: "React, Redux, Tailwind CSS",
        image: planner,
        href: "https://github.com/ZiyaOzgul/Bitirme",
      },
      {
        name: "Weather Forecast",
        stack: "React, Tailwind CSS, OpenWeather API",
        image: weather,
        href: "https://github.com/ZiyaOzgul/React-Weather-App",
      },
      {
        name: "Pokedex",
        stack: "React, Redux, Tailwind CSS",
        image: pokedexWeb,
        href: "https://github.com/ZiyaOzgul/Pokedex-App",
      },
      {
        name: "Notes",
        stack: "React, Redux, Tailwind CSS",
        image: notes,
        href: "https://github.com/ZiyaOzgul/Note-app-MongoDb",
      },
      {
        name: "E-commerce template",
        stack: "React, Tailwind CSS",
        image: shop,
        href: "https://github.com/ZiyaOzgul/E-Commerce-Template",
      },
    ],
  },
  {
    title: "Mobile",
    phone: true,
    items: [
      {
        name: "Forecast",
        stack: "React Native, Redux, Tailwind CSS",
        image: forecast,
        href: "https://github.com/ZiyaOzgul/Native-Weather-App",
      },
      {
        name: "Recipe Book",
        stack: "React Native, Redux, Tailwind CSS",
        image: recipes,
        href: "https://github.com/ZiyaOzgul/Native-Recipe-App",
      },
      {
        name: "To-do",
        stack: "React Native, Redux, Tailwind CSS",
        image: todo,
        href: "https://github.com/ZiyaOzgul/Native-TodoApp-With-Redux",
      },
      {
        name: "Pokedex",
        stack: "React Native, Redux, Tailwind CSS",
        image: pokedexMobile,
        href: "https://github.com/ZiyaOzgul/Native-Pokedex-App",
      },
    ],
  },
];

export {
  contact,
  technologies,
  alsoUsed,
  experiences,
  education,
  skills,
  featuredProjects,
  moreProjects,
};
