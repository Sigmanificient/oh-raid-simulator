import React from "react";
import { createRoot } from "react-dom/client";
import "@fontsource/exo-2/latin-500.css";
import "@fontsource/exo-2/latin-700.css";
import "@fontsource/exo-2/latin-800.css";
import "./style.css";
import App from "./App.jsx";

createRoot(document.getElementById("root")).render(<App />);
