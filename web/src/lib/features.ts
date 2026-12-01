/// <reference types="vite/client" />

// Build-time feature switches.
//
// ACCOUNT_CHECKUP drives the 米游社 account page. It is off in the public build on
// purpose: the page asks for account credentials, and the official roster endpoint
// only accepts a cookie type that web login does not issue, so it cannot complete
// on a hosted service anyway. Enable locally with VITE_ENABLE_ACCOUNT_CHECKUP=true.
export const ACCOUNT_CHECKUP = import.meta.env.VITE_ENABLE_ACCOUNT_CHECKUP === 'true'
