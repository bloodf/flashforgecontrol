import { createApp } from "vue";
import { installOrcaUI } from "@orca-plugins/ui-foundation/src";
import App from "./App.vue";
import "./style.css";
const app = createApp(App);
installOrcaUI(app, document.documentElement.lang, "orange");
app.mount("#app");
