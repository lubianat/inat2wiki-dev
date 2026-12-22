import App from "./App.svelte";
import { restoreRouteFromRedirect } from "./lib/deepLinks.js";
import "./app.css";

// Must run before the app reads the URL.
restoreRouteFromRedirect();

const app = new App({
  target: document.getElementById("app")
});

export default app;
