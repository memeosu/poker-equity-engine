export default function AboutPage() {
  const repo = "https://github.com/memeosu/poker-equity-engine";
  return (
    <>
      <h1>About</h1>
      <p className="lead">A poker analysis and education tool. No real-money features.</p>
      <div className="panel">
        <h2>Architecture</h2>
        <ul>
          <li><strong>engine/</strong>: Python package with a 7-card evaluator, exact and Monte Carlo equity (range vs range with card removal), CFR/CFR+ solvers for Kuhn and Leduc, and a heads-up push/fold Nash solver.</li>
          <li><strong>api/</strong>: FastAPI service exposing <code>/equity</code>, <code>/ranges/parse</code>, <code>/solve/pushfold</code> and <code>/solve/toy</code>, with caching and input validation.</li>
          <li><strong>web/</strong>: this Next.js (App Router) and TypeScript frontend, deployed on Vercel, calling the API configured via <code>NEXT_PUBLIC_API_URL</code>.</li>
        </ul>
        <p>Hand classes follow a fixed 169-label order (AA first, 22 last) shared by the API and the 13x13 grids: suited hands above the diagonal, offsuit below.</p>
      </div>
      <div className="panel">
        <h2>Links</h2>
        <p><a href={repo} target="_blank" rel="noopener noreferrer">Source on GitHub</a></p>
      </div>
    </>
  );
}
