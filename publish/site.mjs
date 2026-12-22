// Where this site is, written out in full.
//
// Almost nothing here needs it. A link committed into a page stays relative,
// because the site is served from `/` on a local server and from `/BTC_pulse/`
// on the host, and a link that names one of those is wrong in the other.
//
// Two things are read by something that has not arrived yet -- the sitemap and
// the schema.org blocks -- and an address in those has nothing to be relative
// to. So they say it in full, and they say it from here rather than each
// keeping a copy.
//
// The catalogue states the same host as the live address of the data, and a
// test holds the two together: on the day the site moves, one of them changing
// alone is a failure rather than a sitemap quietly naming a host nobody serves.

export const SITE = "https://mihaipopescu1985.github.io/BTC_pulse/";
