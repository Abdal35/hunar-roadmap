// Sample / fallback data matching the approved designs (used when the
// backend is not reachable yet — real API data replaces it whenever present).
export const SAMPLE_PROFILE = {
  name:'Muhammad', goal:'Web Developer', level:'Beginner',
  skills:['HTML','CSS'], time_per_day:'2 hours', duration:'2 months',
  learning_style:'Videos + practice', language:'English',
  interests:['Web Development','Python','UI Design','Freelancing'],
  experience:'Beginner', summary:'Beginner learning web development. Wants a day-by-day plan with videos and assignments, 2 hours every evening, to become a web developer in 2 months. Focused on building real projects and learning by doing, one day at a time.',
  complete:true, headline:'Aspiring Web Developer', member_since:'Nov 2026',
};
export const SAMPLE_PROGRESS = { today_done:2, today_total:3, streak:2, time_this_week_minutes:150, percent:12, week_days:[{day:'Mon',done:true},{day:'Tue',done:true},{day:'Wed',done:false},{day:'Thu',done:false},{day:'Fri',done:false},{day:'Sat',done:false},{day:'Sun',done:false}] };
export const SAMPLE_TASKS_TODAY = { day:2, tasks:[
  {id:1,kind:'video',title:'Watch: CSS in 30 minutes (video)',done:true,day:2},
  {id:2,kind:'read',title:'Read: MDN CSS guide',done:true,day:2},
  {id:3,kind:'assignment',title:'Assignment: Style your first page with CSS',done:false,day:2}],
  assignment:{day:2,title:'Style your first page with CSS',description:'Add colours, fonts and spacing to the page you built on Day 1.'} };
export const SAMPLE_REMINDERS = [{id:1,title:'Day 2 assignment is still pending: Style your first page with CSS',detail:'Finish it today to keep your streak going.',day:2,action:'Open Tasks'}];

function day(n,title,learn,videoTitle){ return { day:n, title, learn:learn||['Core concepts for this day','Hands-on practice','Check your understanding'],
  video:{title:videoTitle||title+' — Crash Course',source:'Traversy Media',duration:'~1 hr',url:'https://www.youtube.com'},
  links:[{label:'MDN — reference',url:'https://developer.mozilla.org'},{label:'W3Schools — Tutorial',url:'https://www.w3schools.com'}],
  assignment:'Build a small page using what you learned today.', detail:'Work through the video, read the links, then do the assignment.' } }
function week(n,title,desc,days){ return { week:n, title, description:desc, days } }
export const SAMPLE_ROADMAP = {
  slug:'web-developer', title:'Web Developer', goal:'Web Developer', level:'Beginner', duration:'2 months', total_days:60, template:'web-developer',
  months:[
    { title:'MONTH 1 — FOUNDATIONS', weeks:[
      week(1,'HTML Basics','Learn the structure of every web page.',[ day(1,'What is HTML?',['What HTML is','Tags and elements','Your first page'],'HTML Crash Course'), day(2,'HTML tags & elements',['Headings, paragraphs, links & images','Lists — ordered & unordered','Semantic tags — header, nav, main, footer'],'HTML Crash Course'), day(3,'Forms & inputs'), day(4,'Build your first page') ]),
      week(2,'CSS Basics','Make your pages look beautiful.',[ day(8,'CSS selectors'), day(9,'Colors & fonts') ]),
    ]},
    { title:'MONTH 2 — JAVASCRIPT & PROJECTS', weeks:[
      week(5,'JavaScript Basics','Make your pages interactive.',[ day(29,'Variables & functions'), day(30,'Your first project') ]),
    ]},
  ]};
// Flatten helpers
export function allDays(roadmap){ const out=[]; (roadmap?.months||[]).forEach(m=>m.weeks.forEach(w=>w.days.forEach(d=>out.push({...d,week:w.week,weekTitle:w.title})))); return out }
export const SAMPLE_ADMIN_STATS = { total_users:128, roadmaps_in_library:24, roadmaps_generated:342, tasks_submitted_today:18, active_users_7d:64,
  recent_activity:[{kind:'roadmap',detail:'New roadmap generated: Web Developer',user_name:'Muhammad',created_at:'Today, 10:24 AM'},{kind:'task',detail:'Assignment submitted — Day 2',user_name:'Ayesha',created_at:'Today, 9:41 AM'},{kind:'user',detail:'New user registered',user_name:'Bilal',created_at:'Yesterday, 6:12 PM'},{kind:'roadmap',detail:'New roadmap generated: Python',user_name:'Sara',created_at:'Yesterday, 4:03 PM'}],
  today_progress:{done:86,total:142,percent:61} };
export const SAMPLE_ADMIN_USERS = [
  {id:1,name:'Muhammad',email:'muhammad@example.com',goal:'Web Developer',level:'Beginner',current_roadmap:'Web Developer',progress_percent:12,is_active:true,is_admin:true,joined_at:'2026-11-01'},
  {id:2,name:'Ayesha Khan',email:'ayesha@example.com',goal:'Python',level:'Beginner',current_roadmap:'Python',progress_percent:34,is_active:true,is_admin:false,joined_at:'2026-11-05'},
  {id:3,name:'Bilal Ahmed',email:'bilal@example.com',goal:'Data Analyst',level:'Intermediate',current_roadmap:'Data Analyst',progress_percent:58,is_active:true,is_admin:false,joined_at:'2026-11-12'},
  {id:4,name:'Sara Ali',email:'sara@example.com',goal:'Web Developer',level:'Beginner',current_roadmap:'Web Developer',progress_percent:7,is_active:false,is_admin:false,joined_at:'2026-11-20'},
];
export const SAMPLE_ADMIN_ROADMAPS = [
  {slug:'web-developer',title:'Web Developer',weeks:8,days:60,times_used:142},
  {slug:'python',title:'Python',weeks:12,days:90,times_used:98},
  {slug:'data-analyst',title:'Data Analyst',weeks:8,days:56,times_used:76},
  {slug:'ui-design',title:'UI Design',weeks:6,days:42,times_used:41},
];
export const SAMPLE_ADMIN_REPORTS = [
  {user_name:'Muhammad',done:2,remaining:1,streak:2},{user_name:'Ayesha Khan',done:3,remaining:0,streak:5},{user_name:'Bilal Ahmed',done:1,remaining:2,streak:3},{user_name:'Sara Ali',done:0,remaining:3,streak:1},
];
