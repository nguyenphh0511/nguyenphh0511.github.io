import { Link } from "react-router";
import { writeupEvents, writeupPath, writeups } from "@/content/writeups";
import { setDirection } from "@/navigation";

export default function Writeups() {
  return (
    <>
      <p className="wu-intro" data-reveal>
        How I solved CTF challenges: the recon, the dead ends that taught something, and the step that
        finally worked. Every challenge here is from an event that has already ended.
      </p>

      {writeupEvents.map((ev) => {
        const posts = writeups.filter((w) => w.event === ev.id);
        if (!posts.length) return null;
        return (
          <section key={ev.id} className="wu-event" data-reveal>
            <header className="wu-event__head">
              <h2>{ev.name}</h2>
              <p className="wu-event__meta">
                {[ev.date, ev.note].filter(Boolean).join(" · ")}
                {ev.result && <span className="wu-event__result"> · {ev.result}</span>}
              </p>
            </header>
            <ul className="wu-list">
              {posts.map((w) => (
                <li key={w.slug}>
                  <Link to={writeupPath(w)} viewTransition onClick={() => setDirection(writeupPath(w))}>
                    <span className="wu-list__title">{w.title}</span>
                    <span className="wu-list__meta">
                      {[w.category, w.points != null ? `${w.points} pts` : ""].filter(Boolean).join(" · ")}
                    </span>
                    {w.excerpt && <span className="wu-list__excerpt">{w.excerpt}</span>}
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        );
      })}
    </>
  );
}
