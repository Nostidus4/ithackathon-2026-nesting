import React from "react";
import { createRoot } from "react-dom/client";
// Latin + Vietnamese subsets only (the app is Vietnamese; no Cyrillic/Greek files are shipped)
import "./fonts.css";
import "./index.css";
import { lazy, Suspense } from "react";
import { App } from "./App";
import { ErrorBoundary } from "./components/ErrorBoundary";

const SharedView = lazy(() => import("./components/SharedView"));
const sharedToken = () => /^#\/xem\/([\w-]+)/.exec(location.hash)?.[1];

function Root() {
  const [shared, setShared] = React.useState(sharedToken);
  // a share link opened in a tab where the app already runs only changes the hash
  React.useEffect(() => {
    const h = () => setShared(sharedToken());
    window.addEventListener("hashchange", h);
    return () => window.removeEventListener("hashchange", h);
  }, []);
  return (
    <ErrorBoundary full>
      {shared ? (
        <Suspense key={shared} fallback={null}>
          <SharedView token={shared} />
        </Suspense>
      ) : (
        <App />
      )}
    </ErrorBoundary>
  );
}

createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <Root />
  </React.StrictMode>,
);
