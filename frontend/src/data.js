// Shared helpers only — no sample/demo/fake data lives here anymore.
// Every page shows real data from the API, or an empty state when there is
// nothing yet. (The 34 library roadmaps are real content seeded in the DB,
// and the admin account is seeded from the environment — neither is sample
// user data.)
export function allDays(roadmap){ const out=[]; (roadmap?.months||[]).forEach(m=>m.weeks.forEach(w=>w.days.forEach(d=>out.push({...d,week:w.week,weekTitle:w.title})))); return out }
