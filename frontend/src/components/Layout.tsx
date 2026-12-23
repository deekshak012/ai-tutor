import { Link, Outlet } from "react-router";

/** The frame around every page: a header with the app's name, then the current page. */
export function Layout() {
  return (
    <>
      <header className="app-header">
        <Link to="/" className="app-name">
          ai-tutor
        </Link>
      </header>
      <main className="app-main">
        <Outlet />
      </main>
    </>
  );
}
