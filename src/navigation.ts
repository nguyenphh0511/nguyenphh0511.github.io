import { pages } from "@/content/data";

const order = ["/", ...pages.map((p) => p.path)];

// Position of a path in the site order. A page below a section (a single
// post under /blog) ranks just after that section, so opening it
// slides forward and leaving it slides back.
function rank(path: string) {
  if (path === "/") return 0;
  const i = order.findIndex((p) => p !== "/" && (path === p || path.startsWith(p + "/")));
  const depth = path.split("/").filter(Boolean).length - 1;
  return (i < 0 ? order.length : i) + depth * 0.001;
}

// Tells the page-transition CSS which way to slide. Called from a link's
// onClick, so it runs before React Router starts the view transition.
export function setDirection(to: string) {
  const from = window.location.pathname.replace(/\/+$/, "") || "/";
  document.documentElement.dataset.dir = rank(to) < rank(from) ? "back" : "forward";
}
