import { useEffect, useMemo, useState } from "react";
import { Link, Navigate, useParams } from "react-router";
import DOMPurify from "dompurify";
import { marked } from "marked";
import { site } from "@/content/data";
import { eventOf, findWriteup, loadWriteupBody, writeupPath, writeups } from "@/content/writeups";
import { useArrowNav } from "@/hooks/useArrowNav";
import { setDirection } from "@/navigation";

marked.setOptions({ gfm: true });

// Writeups quote exploit payloads (XSS among them). Sanitising the rendered
// HTML keeps a payload that slipped out of a code span from running here.
function toHtml(md: string) {
  return DOMPurify.sanitize(marked.parse(md, { async: false }) as string);
}

export default function WriteupPost() {
  const { event, slug } = useParams();
  const post = findWriteup(event, slug);
  const [html, setHtml] = useState<string | null>(null);

  const siblings = useMemo(() => (post ? writeups.filter((w) => w.event === post.event) : []), [post]);
  const i = post ? siblings.indexOf(post) : -1;
  const prev = i > 0 ? siblings[i - 1] : null;
  const next = i >= 0 && i < siblings.length - 1 ? siblings[i + 1] : null;

  useEffect(() => {
    if (!post) return;
    document.title = `${post.title} · Blog · ${site.name}`;
    let live = true;
    setHtml(null);
    loadWriteupBody(post).then((md) => live && setHtml(toHtml(md)));
    return () => {
      live = false;
    };
  }, [post]);

  useArrowNav(prev ? writeupPath(prev) : "/blog", next ? writeupPath(next) : undefined);

  if (!post) return <Navigate to="/blog" replace />;
  const ev = eventOf(post);
  const meta = [ev?.name, post.category, post.points != null ? `${post.points} pts` : ""].filter(Boolean);

  return (
    <main id="main" className="page">
      <div className="progress" aria-hidden="true" />
      <div className="wrap">
        <p className="wu-crumb">
          <Link to="/blog" viewTransition onClick={() => setDirection("/blog")}>
            ← Blog
          </Link>
        </p>
        <h1 className="page__title wu-title">{post.title}</h1>
        <p className="wu-meta">{meta.join(" · ")}</p>

        {html === null ? (
          <p className="dim">Loading…</p>
        ) : (
          <article className="prose" dangerouslySetInnerHTML={{ __html: html }} />
        )}

        <nav className="pagenav" aria-label="Previous and next post">
          {prev ? (
            <Link to={writeupPath(prev)} viewTransition onClick={() => setDirection(writeupPath(prev))}>
              ← {prev.title}
            </Link>
          ) : (
            <Link to="/blog" viewTransition onClick={() => setDirection("/blog")}>
              ← All posts
            </Link>
          )}
          {next && (
            <Link to={writeupPath(next)} viewTransition onClick={() => setDirection(writeupPath(next))}>
              {next.title} →
            </Link>
          )}
        </nav>
      </div>
    </main>
  );
}
