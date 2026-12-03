import { lazy, Suspense, type ReactNode } from "react";
import { Navigate, Route, Routes, useParams } from "react-router";
import Layout from "@/components/Layout";
import SectionPage from "@/components/SectionPage";
import { pages } from "@/content/data";
import Home from "@/pages/Home";

// The Markdown renderer and sanitiser are only needed on a writeup page.
const WriteupPost = lazy(() => import("@/pages/WriteupPost"));
import Writeups from "@/sections/Writeups";
import About from "@/sections/About";
import Labs from "@/sections/Labs";
import Competitions from "@/sections/Competitions";
import Projects from "@/sections/Projects";
import Certs from "@/sections/Certs";
import Contact from "@/sections/Contact";

const content: Record<string, ReactNode> = {
  about: <About />,
  labs: <Labs />,
  competitions: <Competitions />,
  writeups: <Writeups />,
  projects: <Projects />,
  certifications: <Certs />,
  contact: <Contact />,
};

function OldWriteupLink() {
  const { event, slug } = useParams();
  return <Navigate to={`/blog/${event}/${slug}`} replace />;
}

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Home />} />
        {pages.map((page) => (
          <Route
            key={page.path}
            path={page.path}
            element={<SectionPage page={page}>{content[page.id]}</SectionPage>}
          />
        ))}
        <Route
          path="/blog/:event/:slug"
          element={
            <Suspense fallback={<main id="main" className="page" />}>
              <WriteupPost />
            </Suspense>
          }
        />
        {/* The blog used to live at /writeups: keep old links working. */}
        <Route path="/writeups" element={<Navigate to="/blog" replace />} />
        <Route path="/writeups/:event/:slug" element={<OldWriteupLink />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
