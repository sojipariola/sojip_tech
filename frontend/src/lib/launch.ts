/**
 * Launch-time switches for what the public pages promise.
 *
 * SOJIP has no payment gateway yet: subscriptions activate immediately and no
 * card is ever collected. Until that changes, the pricing page must not look
 * like it sells anything. Flip PAYMENTS_ENABLED to true ONLY after real payment
 * collection exists AND the payment terms in legal.ts are written.
 */
export const PAYMENTS_ENABLED = false;

/**
 * The line under the price cards. `null` removes it. NOTE: "free forever" is a
 * commitment you'll be held to — decide it deliberately, count who claims it,
 * and have it reflected in the institution's agreement. Edit or remove here.
 */
export const FOUNDING_SCHOOLS_NOTE: string | null =
  "The first 20 schools get Institution free forever. Contact us to claim a spot.";
