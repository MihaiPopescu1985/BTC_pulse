// The question each indicator answers, in plain words.
//
// A name such as `falls_share_21` says how a series is computed and not what
// it is for. These twenty are the ones chosen because each answers something a
// reader might ask about a day; the rest of the table is data to draw, and has
// no question.
//
// `reads` says what a high or a low value means, which the unit cannot.

/** @type {Record<string, {asks: string, reads: string}>} */
export const QUESTIONS = {
  r1: {
    asks: "How much did the price change today?",
    reads: "0.05 is about 5% up.",
  },
  day_range: {
    asks: "How far did the price travel during the day?",
    reads: "The day's highest price against its lowest.",
  },
  upper_wick_ratio: {
    asks: "How much of the day's rise was given back?",
    reads: "The part of the day's range above both the open and the close.",
  },
  lower_wick_ratio: {
    asks: "How much of the day's fall was won back?",
    reads: "The part of the day's range below both the open and the close.",
  },
  relative_volume_21: {
    asks: "Was more traded than usual?",
    reads: "Above 1 is more than the average of the last 21 days, on one exchange.",
  },
  change_30: {
    asks: "Where has the price gone this month?",
    reads: "The change over 30 days.",
  },
  change_200: {
    asks: "Where has the price gone over the longer run?",
    reads: "The change over 200 days.",
  },
  ER_21: {
    asks: "Did the price go straight there, or back and forth?",
    reads: "Near 1 is straight and near 0 is back and forth, over 21 days. That length is a habit: none was shown to be better.",
  },
  vol_21: {
    asks: "How wild are the days lately?",
    reads: "Higher is wilder, over the last 21 days.",
  },
  wild_falls_21: {
    asks: "Are the falls wilder than the rises?",
    reads: "Above 0.5 they are, against the average day of the last 21.",
  },
  from_high_365: {
    asks: "How far is the price below its highest of the last year?",
    reads: "At 0 it is at the highest.",
  },
  run_length: {
    asks: "How many days in a row has the price gone the same way?",
    reads: "Below 0 it has been falling.",
  },
  switch_rate_49: {
    asks: "Does the direction keep changing?",
    reads: "The share of the last 49 days that went the other way than the day before. That length is a habit: none was shown to be better.",
  },
  amount_7: {
    asks: "How much bitcoin moved?",
    reads: "Added up over 7 days, with the change that comes back to the sender.",
  },
  transactions_7: {
    asks: "How many transactions were there?",
    reads: "Added up over 7 days.",
  },
  large_share_7: {
    asks: "What share of the transactions were very large?",
    reads: "Those of 1000 BTC or more, over 7 days.",
  },
  median_fee_rate: {
    asks: "Is it expensive to use Bitcoin?",
    reads: "Half of the day's transactions paid this rate or less.",
  },
  splitting_7: {
    asks: "Are coins being split or merged?",
    reads: "Above 0 more coins are created than used up, over 7 days.",
  },
  large_held_change_30: {
    asks: "Are the largest addresses gaining or losing?",
    reads: "The 30-day change in the share of all bitcoin held by addresses with 1000 BTC or more.",
  },
  addresses_change_30: {
    asks: "Are more addresses holding bitcoin?",
    reads: "The change in their number over 30 days. An address is not a person.",
  },
};

/** The question a series answers, or an empty string for one that has none. */
export const questionOf = (name) => (Object.hasOwn(QUESTIONS, name) ? QUESTIONS[name].asks : "");
