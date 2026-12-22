// The theme switch, on a page that needs nothing else.
//
// A page written offline states itself; the only thing its markup cannot carry
// is the button in the header, which has to be wired to something. This is
// that, and deliberately nothing more: a document's script may enrich what the
// page says and may never say anything of its own.

import { installTheme } from "./theme.js";

installTheme(document.getElementById("theme"));
