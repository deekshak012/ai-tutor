// The entry point index.html loads: mount the app into the page's #root element.
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router";
import { App } from "./App";
import "./styles.css";

const root = document.getElementById("root");
if (!root) throw new Error("index.html has no #root element");

createRoot(root).render(
  <StrictMode>
    {/* BrowserRouter keeps the page in step with the address bar's URL. */}
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </StrictMode>,
);
