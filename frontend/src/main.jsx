import React from "react";
import { createRoot } from "react-dom/client";
import App from "./App.v2.jsx";
import "./style.css";
import "./style.v2.css";

createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
