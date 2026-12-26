import React from "react";
import { createRoot } from "react-dom/client";
// Latin + Vietnamese subsets only (the app is Vietnamese; no Cyrillic/Greek files are shipped)
import "./fonts.css";
import "./index.css";
import { App } from "./App";

createRoot(document.getElementById("root")!).render(<React.StrictMode><App /></React.StrictMode>);
