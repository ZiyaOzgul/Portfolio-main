import { useLayoutEffect } from "react";
import {
  Routes,
  Route,
  useLocation,
  useNavigationType,
} from "react-router-dom";

import {
  About,
  Contact,
  Experience,
  Hero,
  Navbar,
  Tech,
  Works,
  CV,
} from "./components/index";

// A followed link opens its page at the top; back and forward keep their place.
const useScrollReset = () => {
  const { pathname } = useLocation();
  const type = useNavigationType();
  useLayoutEffect(() => {
    if (type === "PUSH") window.scrollTo({ top: 0, behavior: "instant" });
  }, [pathname, type]);
};

const App = () => {
  useScrollReset();
  return (
    <div className="relative z-0 bg-primary print:bg-white">
      <Routes>
        <Route
          path="/"
          element={
            <>
              <Navbar />
              <Hero />
              <About />
              <Experience />
              <Works />
              <Tech />
              <Contact />
            </>
          }
        />
        <Route path="/cv" element={<CV />} />
      </Routes>
    </div>
  );
};

export default App;
