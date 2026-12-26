import React from "react";
import { createRoot } from "react-dom/client";
// Latin + Vietnamese subsets only (the app is Vietnamese; no Cyrillic/Greek files are shipped)
import "./fonts.css";
import "./index.css";
import { lazy, Suspense } from "react";
import { App } from "./App";

const SharedView = lazy(() => import("./components/SharedView"));
const shared = /^#\/xem\/([\w-]+)/.exec(location.hash)?.[1];

createRoot(document.getElementById("root")!).render(<React.StrictMode>{shared ? <Suspense fallback={null}><SharedView token={shared} /></Suspense> : <App />}</React.StrictMode>);
