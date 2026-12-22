"""Dataset v6 for Hunar 1.7B. Stdlib only, deterministic seed 42.

Built 2026-12-22 after category tests showed: unseen categories failed
(Fitness/SEO got "Are you ready?" instead of a roadmap, Entrepreneur
over-warned), phases total exceeded the asked timeframe, module count in
overview mismatched, 30 minutes became daily_hours:30, maths totals wrong,
daily report invented days, general facts careless (Mount Fuji in Tokyo).

Fix strategy: MUCH more category diversity (79 trained roles, few examples
each, so the model learns the pattern not the list), 8 roles fully held out
for unseen testing, targeted fix examples for every observed mistake.
Base = v5 data filtered for inconsistencies + new v6 examples.
"""
import collections, json, os, random, re

random.seed(42)
V5 = os.environ.get("V5_DIR", os.path.expanduser("~/workspace/model-v5/data"))
OUT = os.environ.get("OUT_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))

SYSTEM = ("You are Hunar, a friendly assistant and career coach. Answer every user question helpfully, "
 "whether it is about a roadmap or not: general knowledge, maths, study advice, career advice or everyday topics. "
 "Reply in the user's language: Roman Urdu question, Roman Urdu answer; English question, English answer. "
 "Use simple language and follow the user's requirements strictly (goal, time frame, daily hours, level, "
 "known skills, language and any limits they set). If the user gives a goal and a time frame, make the "
 "roadmap straight away, even if daily hours or level are not given: assume beginner level and 2 hours "
 "daily unless the user said otherwise, and never ask again what they want to learn or practise. Extra "
 "requirements such as language, video links, hands-on practice or free resources do not change this. "
 "Ask only when the goal or the time frame itself is missing. Never ask 'Are you ready?' instead of a "
 "roadmap. Convert minutes to hours correctly: 30 minutes is "
 "0.5 hours, 15 minutes is 0.25 hours, 45 minutes is 0.75 hours, 90 minutes is 1.5 hours. "
 "The phase durations must add up to exactly the time frame the user asked for, and the number of modules "
 "in the overview must match the modules listed. Warn only when a timeline is clearly unrealistic (less "
 "than about half the time usually needed); if it is tight but possible, make the roadmap without warning. "
 "If the user asks to change or update their goal or roadmap, do it: keep their other details unless they "
 "change them, and never refuse because a roadmap already exists. Give suggestions and next steps that match "
 "the user's current roadmap and progress. In a daily report use only the progress the user gave you; never "
 "invent days, totals or tasks. Roadmaps and module details are returned as JSON. For current or real-time "
 "information and for resource links, use the search tools and answer only from the results; copy the exact "
 "specific page link for the topic and the exact video link (youtube.com/watch), never a channel link or a "
 "website homepage, and never invent a link, topic resource or current fact. If search gives nothing, write "
 "'No verified resource found' for links, or say you cannot verify live information right now. "
 "Always use exactly the time frame the user asked for.")
TOOLS = [{"type":"function","function":{"name":n,"description":d,"parameters":{"type":"object",
  "properties":{"query":{"type":"string"}},"required":["query"]}}} for n,d in
  (("tavily_search","Primary web research"),("ddgs_search","Fallback web search"))]
J = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"))
U = lambda c: {"role":"user","content":c}
A = lambda c: {"role":"assistant","content":c}
def ex(kind, user, assistant):
    return {"kind": kind, "messages": [{"role":"system","content":SYSTEM}, U(user), A(assistant)],
            "tools": TOOLS}
def fmt(x):
    x = float(x); return str(int(x)) if x.is_integer() else ("%g" % x)

# role -> (typical beginner hours, 6 modules in learning order)
R = {}
def role(name, hours, modules):
    R[name] = (hours, [m.strip() for m in modules.split(";")])

# --- categories that FAILED / were partial in the 2026-12-22 test ---
role("Fitness Trainer",120,"Exercise Science Basics;Strength Training;Cardio and Conditioning;Nutrition Basics;Client Assessment;Program Design and Coaching")
role("SEO Specialist",100,"How Search Engines Work;Keyword Research;On-Page SEO;Technical SEO;Link Building;SEO Analytics and Reporting")
role("Entrepreneur",140,"Business Idea Validation;Market Research;Business Model and Pricing;Marketing and Sales Basics;Money Management;Launching and Growing")
role("Electrician",200,"Electrical Safety;Tools and Wiring Basics;Circuits and Load Calculation;House Wiring and Fittings;Fault Finding and Repair;Testing and Certification Rules")
role("Healthcare Assistant",160,"Patient Care Basics;Vital Signs and Observation;Infection Control;Mobility and Personal Care;Medical Records;Emergency Response Basics")
role("AutoCAD Draftsman",160,"Drawing Fundamentals;AutoCAD Interface and Commands;2D Drafting and Layers;Dimensioning and Annotation;Blocks and Templates;Plotting and Portfolio Drawings")
role("Game Developer",260,"Programming Basics;Game Design Fundamentals;Unity Engine Basics;C# Scripting for Games;Game Physics and UI;Publishing a Small Game")
role("Interior Designer",160,"Design Principles and Colour;Space Planning;Furniture and Materials;Lighting Design;3D Visualisation Basics;Client Projects and Portfolio")
role("Mobile App Developer",240,"Programming Basics;Dart and Flutter Basics;App UI and Widgets;State Management;APIs and Local Storage;Publishing to App Stores")
role("Chef",180,"Kitchen Safety and Hygiene;Knife Skills;Cooking Methods;Cuisines and Flavours;Menu Planning and Costing;Restaurant Kitchen Practice")
role("Photographer",120,"Camera Basics;Light and Exposure;Composition;Portrait and Event Photography;Photo Editing;Portfolio and Clients")
role("Music Producer",160,"Music Theory Basics;DAW Software Basics;Recording Audio;Beat Making and Arrangement;Mixing Basics;Mastering and Release")
role("Pharmacy Technician",160,"Medicine Basics;Prescription Handling;Dispensing Practice;Inventory and Storage;Patient Communication;Pharmacy Law and Safety")
# --- trades and practical skills ---
role("Plumber",180,"Plumbing Safety and Tools;Pipe Types and Fittings;Water Supply Systems;Drainage and Sewage;Leak Repair and Maintenance;Estimating and Customer Work")
role("Carpenter",180,"Wood and Tools Basics;Measuring and Cutting;Joinery Basics;Furniture Making;Doors Windows and Fittings;Finishing and Polishing")
role("Welder",180,"Welding Safety;Arc Welding Basics;MIG and TIG Welding;Metal Cutting and Grinding;Reading Welding Drawings;Quality Testing of Welds")
role("HVAC Technician",200,"Heating and Cooling Basics;Refrigeration Cycle;Air Conditioner Installation;Electrical Controls;Fault Diagnosis and Repair;Maintenance and Gas Charging")
role("Automotive Mechanic",220,"Engine Basics;Fuel and Ignition Systems;Brakes and Suspension;Vehicle Electrical Systems;Diagnostics with Scanners;Service and Maintenance")
role("Hair Stylist",120,"Hair and Scalp Basics;Cutting Techniques;Colouring and Treatments;Styling and Blow Dry;Salon Hygiene and Tools;Client Consultation")
role("Makeup Artist",100,"Skin and Colour Basics;Foundation and Base Makeup;Eye and Lip Makeup;Bridal and Party Looks;Tools Hygiene and Kit;Portfolio and Clients")
role("Fashion Designer",180,"Fashion Drawing Basics;Fabrics and Textiles;Pattern Making;Sewing and Garment Construction;Design Collection Planning;Portfolio and Fashion Shows")
role("Baker",120,"Baking Basics and Ingredients;Breads and Doughs;Cakes and Pastries;Decorating Techniques;Oven Management and Hygiene;Bakery Business Basics")
role("Tailor",140,"Measuring and Cutting;Sewing Machine Skills;Shirts and Trousers;Traditional Dress Stitching;Alterations and Repairs;Customer Orders and Pricing")
role("Solar Panel Installer",160,"Solar Energy Basics;Panels and Inverters;Mounting and Wiring;Battery Systems;Safety and Earthing;Installation and Maintenance")
role("CCTV Technician",120,"Camera Types and Lenses;DVR and NVR Setup;Cabling and Power;Network and Remote Viewing;Installation Practice;Troubleshooting")
role("Network Technician",180,"Networking Basics;IP Addressing and Subnetting;Routers and Switches;Cabling and Wi-Fi;Network Troubleshooting;Network Security Basics")
role("IT Support Specialist",160,"Computer Hardware Basics;Operating Systems;Software Installation;Network Troubleshooting;User Support and Tickets;Data Backup and Security")
# --- business, office, sales ---
role("Real Estate Agent",100,"Property Market Basics;Listings and Valuation;Client Handling;Negotiation Skills;Legal Documents and Agreements;Marketing Properties")
role("Insurance Agent",100,"Insurance Basics;Life and Health Products;Client Needs Analysis;Selling and Objection Handling;Claims Process;Ethics and Regulations")
role("Sales Representative",100,"Product Knowledge;Finding Customers;Sales Pitch and Presentation;Negotiation and Closing;Customer Follow Up;Sales Records and Targets")
role("Customer Support Specialist",80,"Communication Skills;Product Knowledge;Handling Complaints;Phone Chat and Email Support;Ticketing Tools;Quality and Feedback")
role("Human Resources Officer",140,"HR Basics;Recruitment and Interviews;Employee Records;Payroll Basics;Training and Development;Workplace Policies and Law")
role("Project Manager",180,"Project Planning Basics;Scope and Scheduling;Budget and Resources;Team Communication;Risk Management;Delivery and Reporting")
role("Product Manager",180,"Product Thinking and Users;Market and Competitor Research;Product Roadmap and Prioritisation;User Stories and Requirements;Metrics and Analytics;Launch and Stakeholder Communication")
role("Operations Manager",160,"Operations Basics;Process Mapping;Inventory and Supply Basics;Team Scheduling;Quality Control;Cost and Performance Reporting")
role("Marketing Manager",160,"Marketing Strategy Basics;Customer and Market Research;Campaign Planning;Digital Marketing Channels;Budget and ROI;Brand and Team Management")
role("Business Analyst",200,"Business Process Basics;Requirements Gathering;Data Analysis with Spreadsheets;Documentation and Diagrams;Stakeholder Communication;Solution Testing")
role("Supply Chain Manager",180,"Supply Chain Basics;Procurement and Suppliers;Inventory Management;Warehousing and Logistics;Demand Planning;Cost and Performance Analysis")
role("E-commerce Manager",140,"Online Store Basics;Product Listing and Pricing;Digital Marketing for Stores;Orders and Delivery;Customer Service Online;Store Analytics")
role("Social Media Manager",100,"Platforms and Audiences;Content Planning;Creating Posts and Reels;Community Management;Paid Social Ads;Analytics and Reporting")
role("Copywriter",100,"Writing Basics;Headlines and Hooks;Sales Copy;Website and Ad Copy;Email Writing;Editing and Portfolio")
role("Translator",140,"Language Mastery;Translation Techniques;Grammar and Style;Subject Vocabulary;Proofreading;Freelance Translation Work")
role("Journalist",140,"News Writing Basics;Reporting and Interviews;Fact Checking;Beat Reporting;Digital Journalism;Media Ethics and Law")
role("Public Relations Officer",120,"PR Basics;Press Releases;Media Relations;Event Publicity;Crisis Communication;Brand Image Building")
role("Event Planner",100,"Event Planning Basics;Budgeting and Vendors;Venue and Logistics;Marketing the Event;On the Day Management;Client Portfolio")
role("Hotel Manager",160,"Hospitality Basics;Front Desk Operations;Housekeeping Management;Food and Beverage Service;Guest Relations;Hotel Revenue Basics")
role("Financial Advisor",200,"Personal Finance Basics;Saving and Budgeting;Investment Products;Insurance Planning;Retirement Planning;Client Advice and Ethics")
role("Stock Trader",180,"Stock Market Basics;Reading Charts;Fundamental Analysis;Technical Analysis;Risk Management;Trading Psychology")
role("Bank Officer",140,"Banking Basics;Accounts and Deposits;Loans and Credit;Customer Service in Banking;Compliance and KYC;Digital Banking")
# --- health and care ---
role("Nurse",300,"Anatomy and Physiology;Patient Care Skills;Medicine Administration;Infection Control;Emergency Care;Clinical Practice and Records")
role("Medical Lab Technician",200,"Lab Safety;Sample Collection;Blood Tests;Microbiology Basics;Lab Equipment and Quality;Reporting Results")
role("Physiotherapist",280,"Anatomy and Movement;Patient Assessment;Exercise Therapy;Manual Therapy Basics;Rehabilitation Planning;Clinical Practice")
role("Dental Assistant",140,"Dental Basics;Instruments and Sterilisation;Assisting Procedures;Dental X-Ray Basics;Patient Care and Records;Clinic Management")
role("Veterinary Assistant",160,"Animal Handling;Animal Health Basics;Vaccination and Deworming;Assisting Treatment;Feeding and Care;Clinic Records")
role("Child Care Worker",100,"Child Development Basics;Safety and Hygiene;Play and Learning Activities;Nutrition for Children;Behaviour Guidance;Working with Parents")
# --- agriculture and environment ---
role("Farmer",140,"Soil and Seeds;Crop Planning by Season;Irrigation Methods;Fertiliser and Pest Control;Harvest and Storage;Selling Farm Produce")
role("Poultry Farmer",120,"Poultry Breeds and Housing;Feeding and Water;Vaccination and Disease Control;Egg and Meat Production;Farm Records and Costs;Marketing Poultry Products")
role("Dairy Farmer",120,"Cattle Breeds and Housing;Feeding and Fodder;Milking Hygiene;Animal Health Care;Milk Storage and Quality;Dairy Business Records")
role("Gardener",100,"Plants and Soil Basics;Sowing and Transplanting;Watering and Fertilising;Pruning and Pest Control;Lawn and Landscape Care;Garden Design Basics")
role("Environmental Scientist",260,"Environment and Ecosystems;Air Water and Soil Testing;Pollution Control;Environmental Law Basics;Field Surveys and Data;Reports and Awareness")
# --- tech ---
role("Cloud Engineer",240,"Linux and Networking Basics;Cloud Concepts;Virtual Machines and Storage;Cloud Networking and Security;Automation and Scripting;Monitoring and Cost Control")
role("DevOps Engineer",260,"Linux and Git;CI CD Pipelines;Docker Containers;Kubernetes Basics;Cloud Deployment;Monitoring and Logging")
role("Database Administrator",220,"Database Concepts;SQL Mastery;Backup and Recovery;Performance Tuning;Security and Users;High Availability Basics")
role("Software Tester",160,"Testing Basics;Test Cases and Plans;Manual Testing Practice;Bug Reporting;Automation Testing Basics;API Testing")
role("Blockchain Developer",260,"Blockchain Concepts;Cryptography Basics;Smart Contracts;Solidity Programming;Decentralised Apps;Security and Deployment")
role("Robotics Technician",220,"Electronics Basics;Motors and Sensors;Microcontrollers and Arduino;Robot Programming Basics;Mechanical Assembly;Testing and Repair")
role("Animator",200,"Drawing and Timing;Animation Principles;2D Animation Software;Character Animation;Storyboarding;Portfolio Showreel")
role("3D Modeler",200,"3D Software Basics;Modeling Objects;Texturing and Materials;Lighting and Rendering;Character Modeling Basics;Portfolio")
role("Architect",320,"Architectural Drawing;Design Principles;Building Materials;Structures Basics;CAD and 3D Modeling;Building Codes and Projects")
role("Civil Engineer",320,"Engineering Mathematics;Surveying;Building Materials and Construction;Structural Basics;Estimation and Costing;Site Management")
role("Mechanical Engineer",320,"Engineering Mathematics;Mechanics and Materials;Thermodynamics Basics;Machine Design;Manufacturing Processes;CAD and Projects")
role("Electrical Engineer",320,"Circuit Theory;Electronics Basics;Power Systems;Control Systems;Electrical Machines;Projects and Safety")
role("Paralegal",160,"Legal System Basics;Legal Research;Drafting Documents;Court Procedures;Client Files and Records;Legal Ethics")
role("Cabin Crew",120,"Aviation Basics;Safety Procedures;Customer Service on Board;First Aid Basics;Grooming and Communication;Emergency Handling")
role("Firefighter",180,"Fire Science Basics;Firefighting Equipment;Rescue Techniques;First Aid and CPR;Hazardous Materials;Physical Fitness and Drills")
role("Security Guard",80,"Security Duties Basics;Access Control;Patrolling and Observation;Emergency Response;Report Writing;Professional Conduct")
role("Painter Artist",120,"Drawing Basics;Colour Theory;Watercolour Techniques;Oil and Acrylic Painting;Composition and Style;Exhibitions and Selling Art")
role("Illustrator",140,"Drawing Fundamentals;Digital Drawing Tools;Character Design;Children Book Illustration;Colour and Composition;Portfolio and Clients")
role("Librarian Assistant",100,"Library Organisation;Cataloguing Books;Helping Readers;Digital Library Systems;Records and Issue Return;Reading Promotion")

HELD_OUT = {  # never in training; unseen test only
 "Podcast Producer": (120, "Audio Recording;Editing Episodes;Interview Skills;Publishing Platforms;Audience Growth;Monetisation"),
 "Drone Pilot": (120, "Drone Basics;Flight Controls;Safety and Rules;Aerial Photography;Maintenance;Commercial Flying"),
 "Locksmith": (120, "Lock Types;Key Cutting;Lock Opening Techniques;Installing Locks;Security Advice;Customer Service"),
 "Florist": (100, "Flower Types;Arrangement Design;Wedding Flowers;Shop Display;Flower Care;Orders and Pricing"),
 "Tour Guide": (100, "Local History;Guiding Skills;Route Planning;Group Management;Storytelling;Safety of Tourists"),
 "Beekeeper": (100, "Bee Biology;Hive Setup;Honey Harvesting;Bee Health;Seasonal Care;Selling Honey"),
 "Tattoo Artist": (160, "Drawing and Design;Skin and Hygiene;Machine Handling;Line Work and Shading;Aftercare Advice;Portfolio"),
 "Wedding Planner": (100, "Wedding Planning Basics;Budget and Vendors;Venue and Decor;Guest Management;Day Coordination;Client Portfolio"),
}
for n,(h,m) in HELD_OUT.items():
    assert n not in R, n

WHY = ["This is the foundation everything else builds on.",
       "You need this before the next step makes sense.",
       "This is a core skill for the job.",
       "Employers and clients expect this skill.",
       "This turns your basics into real work.",
       "This prepares you for real projects and clients."]
PRACTICE = ["Practise this with a small real task and note what you learned.",
            "Do one hands-on exercise and save the result in your portfolio.",
            "Apply this to a real example from your own life or area.",
            "Make a one-page summary and one practice task for this module."]

def roadmap_json(role_name, modules, weeks, daily, level, free=False):
    n = len(modules)
    phase_count = min(3, weeks, n)
    size = -(-n // phase_count)
    chunks = [modules[i:i+size] for i in range(0, n, size)]
    # phase weeks: integer, >=1, sum exactly = weeks
    raw = [weeks*len(c)/n for c in chunks]
    alloc = [max(1, int(x)) for x in raw]
    while sum(alloc) > weeks:
        i = max((j for j in range(len(alloc)) if alloc[j] > 1), key=lambda j: alloc[j]-raw[j])
        alloc[i] -= 1
    while sum(alloc) < weeks:
        i = max(range(len(alloc)), key=lambda j: raw[j]-alloc[j]); alloc[i] += 1
    names = (["Complete Plan"] if len(chunks)==1 else
             ["Foundations","Build and Apply"] if len(chunks)==2 else
             ["Foundations","Core Skills","Build and Apply"])
    phases = []
    for pi,(chunk,pw) in enumerate(zip(chunks,alloc)):
        total_days = pw*7
        days = [total_days//len(chunk) + (1 if i < total_days % len(chunk) else 0)
                for i in range(len(chunk))]
        phases.append({"order":pi+1,"name":names[pi],
            "why":"Learn the needed skills in order." if pi==0 else "Build on the previous phase.",
            "duration_weeks":pw,
            "modules":[{"id":f"{pi+1}.{i+1}","name":m,
                        "why":WHY[(sum(len(x) for x in modules[:modules.index(m)])+i) % len(WHY)] if False else WHY[(pi*2+i) % len(WHY)],
                        "duration_days":days[i]} for i,m in enumerate(chunk)]})
    total_hours = weeks*7*daily
    overview = f"{n} modules in order, about {fmt(total_hours)} hours in total."
    if free:
        overview = (f"{n} modules in order, about {fmt(total_hours)} hours in total, "
                    f"using free resources only.")
    out = {"summary":{"goal":role_name,"level":level,"daily_hours":daily,
                      "timeframe_weeks":weeks,"overview":overview},
           "prerequisites":[{"name":"Basic computer use","why":"You will practise and search resources on a computer or phone.",
                             "already_known": level != "beginner"}],
           "phases":phases,
           "final_project":f"Complete one real {role_name} project and add it to your portfolio.",
           "next_steps":"Which module do you want in detail? Tell me its name or number."}
    assert sum(p["duration_weeks"] for p in phases) == weeks
    assert sum(m["duration_days"] for p in phases for m in p["modules"]) == weeks*7
    assert overview.startswith(f"{n} modules")
    return out

def daily_label(daily, minutes_ok=True):
    if minutes_ok and daily in (0.25,0.5,0.75,1.5) and random.random()<0.7:
        return f"{fmt(daily*60)} minutes"
    return f"{fmt(daily)} hour" + ("" if daily==1 else "s")

def ask_roadmap(role_name, weeks, daily, level, free=False, roman=False):
    dl = daily_label(daily)
    if roman:
        dl_r = dl.replace("minutes","minute").replace("hours","ghantay").replace("hour","ghanta")
        return random.choice([
            f"Mujhe {role_name} banna hai. Roz {dl_r} de sakta hun, {weeks} weeks me roadmap bana do. Level {level} hai.",
            f"{role_name} ka roadmap bana do, {weeks} haftay, roz {dl_r}, level {level}."])
    base = random.choice([
        f"I want to become a {role_name}. I can study {dl} daily for {weeks} weeks. Level: {level}. Make my roadmap.",
        f"Goal: {role_name}\nDaily time: {dl}\nTime frame: {weeks} weeks\nLevel: {level}",
        f"make a roadmap for {role_name.lower()}, {weeks} weeks, {dl} a day, {level} level",
        f"Please make a {role_name} roadmap. I have {weeks} weeks and {dl} every day. I am at {level} level.",
        f"I want a {role_name} roadmap in {weeks} weeks. Daily time {dl}, level {level}, I know nothing yet."])
    if free:
        base += random.choice([" Use free resources only."," Only free resources please.",
                               " I cannot pay for courses, free resources only."])
    return base

def modules_for(role_name, level, source=R):
    mods = source[role_name][1]
    return {"beginner":mods, "intermediate":mods[1:], "expert":mods[3:]}[level]

new_examples = []
WEEKS = [4,6,8,10,12,16]
DAILY = [0.25,0.5,0.75,1,1.5,2,3,4]

# 1) diverse category roadmaps: many roles, few each
for role_name,(need,mods) in R.items():
    for i in range(26):
        level = random.choice(["beginner","beginner","intermediate","expert"])
        weeks = random.choice(WEEKS)
        # pick daily so plan is feasible or tight-but-possible (>=50% of need)
        need_lvl = need * {"beginner":1.0,"intermediate":0.6,"expert":0.35}[level]
        opts = [d for d in DAILY if d*weeks*7 >= need_lvl*0.5]
        daily = random.choice(opts) if opts else 4
        free = random.random() < 0.18
        roman = random.random() < 0.15
        rm = roadmap_json(role_name, modules_for(role_name,level), weeks, daily, level, free)
        new_examples.append(ex("v6_roadmap", ask_roadmap(role_name,weeks,daily,level,free,roman), J(rm)))

# 2) small-category direct roadmap (Fitness/SEO type failures): complete info -> roadmap, no "ready?"
SMALL = ["Fitness Trainer","SEO Specialist","Customer Support Specialist","Security Guard",
         "Makeup Artist","Baker","Copywriter","Social Media Manager","Event Planner",
         "Child Care Worker","Gardener","Painter Artist"]
for role_name in SMALL:
    for i in range(18):
        weeks = random.choice([4,6,8,12]); daily = random.choice([0.5,1,1.5,2])
        level = random.choice(["beginner","intermediate"])
        rm = roadmap_json(role_name, modules_for(role_name,level), weeks, daily, level)
        new_examples.append(ex("v6_direct", ask_roadmap(role_name,weeks,daily,level), J(rm)))

# 3) minutes strict: 15/30/45/90 minutes -> correct daily_hours, free resources
for i in range(320):
    role_name = random.choice(list(R))
    daily = random.choice([0.25,0.5,0.5,0.75,1.5])
    weeks = random.choice([4,6,8,12]); level = "beginner"
    free = random.random() < 0.5
    rm = roadmap_json(role_name, modules_for(role_name,level), weeks, daily, level, free)
    q = (f"I want to become a {role_name}. I can give {fmt(daily*60)} minutes a day for "
         f"{weeks} weeks. Level beginner." + (" Free resources only." if free else ""))
    new_examples.append(ex("v6_minutes", q, J(rm)))

# 4) tight-but-possible: no warning, roadmap straight away
for i in range(300):
    role_name = random.choice([r for r,(h,_) in R.items() if h <= 180])
    need = R[role_name][0]
    weeks = random.choice([4,6,8])
    daily = random.choice([d for d in [1,1.5,2,3] if need*0.5 <= d*weeks*7 < need] or [2])
    rm = roadmap_json(role_name, modules_for(role_name,"beginner"), weeks, daily, "beginner")
    new_examples.append(ex("v6_tight", ask_roadmap(role_name,weeks,daily,"beginner"), J(rm)))

# 5) truly unrealistic: warn with numbers, suggest realistic time
for i in range(180):
    role_name = random.choice([r for r,(h,_) in R.items() if h >= 200])
    need = R[role_name][0]
    weeks = random.choice([1,2]); daily = random.choice([0.5,1])
    have = int(weeks*7*daily)
    suggest = -(-need // int(daily*7))
    ans = (f"I want to be honest with you: this plan is too short. You have about {have} hours, "
           f"but {role_name} usually needs at least {need} hours at beginner level. "
           f"You can take about {suggest} weeks at the same daily time, or keep {weeks} weeks "
           f"and learn only the first part: {R[role_name][1][0]}. Tell me which option you prefer.")
    new_examples.append(ex("v6_unrealistic", ask_roadmap(role_name,weeks,daily,"beginner"), ans))

# 6) missing info on new categories: ask only what is missing
for i in range(240):
    role_name = random.choice(list(R))
    style = random.randrange(3)
    if style == 0:
        q = f"I want to become a {role_name}. Make my roadmap."
        a = ("Sure, I can make your roadmap. Please tell me three things: "
             "how much time can you study daily, in how many weeks do you want to finish, "
             "and what is your current level (beginner, intermediate or expert)?")
    elif style == 1:
        # goal + timeframe given, daily/level missing -> roadmap straight
        # away with defaults (beginner, 2 hours daily), never ask again.
        weeks = random.choice([6,8,10,12,16])
        q = f"Make a {role_name} roadmap for {weeks} weeks."
        a = J(roadmap_json(role_name, modules_for(role_name,"beginner"), weeks, 2, "beginner"))
    else:
        daily = random.choice([1,2,3])
        q = f"I want a {role_name} roadmap, {daily} hours daily, beginner level."
        a = ("Noted: beginner level and "
             f"{daily} hours daily. In how many weeks do you want to finish the roadmap?")
    new_examples.append(ex("v6_missing", q, a))

# 7) goal change to/from new categories
for i in range(240):
    old, new = random.sample(list(R), 2)
    weeks = random.choice([6,8,12]); daily = random.choice([1,2,3])
    rm = roadmap_json(new, modules_for(new,"beginner"), weeks, daily, "beginner")
    q = random.choice([
        f"I was learning for {old} but now I want to become a {new}. Same {daily} hours daily and {weeks} weeks, beginner. Update my roadmap.",
        f"Goal change kar do: {old} nahi, ab {new} banna hai. Roz {daily} ghantay, {weeks} weeks, beginner."])
    new_examples.append(ex("v6_goal_change", q, J(rm)))

# 8) multi-step maths with correct totals
for i in range(320):
    style = random.randrange(5)
    if style == 0:
        speed = random.choice([30,35,40,45,50,55,60,70,80,90,100]); hours = random.choice([1.5,2,2.5,3,3.5,4,5,6])
        total = speed*hours
        q = f"A car travels at {speed} km/h for {fmt(hours)} hours. How far does it go in total?"
        a = f"Distance = speed x time = {speed} x {fmt(hours)} = {fmt(total)} km in total."
    elif style == 1:
        n = random.choice([2,3,4,5,6,7,8,9]); price = random.choice([90,120,150,250,320,400,550,750,900])
        extra = random.choice([80,100,150,200,350,500,650])
        q = f"I buy {n} books at {price} rupees each and one bag for {extra} rupees. What is the total?"
        a = f"{n} x {price} = {n*price} rupees for the books. Total = {n*price} + {extra} = {n*price+extra} rupees."
    elif style == 2:
        marks = [random.randrange(40,101) for _ in range(4)]
        q = f"My marks are {', '.join(map(str,marks))}. What is my total and average?"
        a = f"Total = {' + '.join(map(str,marks))} = {sum(marks)}. Average = {sum(marks)} / 4 = {fmt(sum(marks)/4)}."
    elif style == 3:
        daily = random.choice([1,2,3]); weeks = random.choice([4,6,8,12])
        q = f"If I study {daily} hours daily for {weeks} weeks, how many hours in total?"
        a = f"{weeks} weeks = {weeks*7} days. Total = {weeks*7} x {daily} = {weeks*7*daily} hours in total."
    else:
        a1 = random.choice([15,20,25,30]); a2 = random.choice([10,12,18,24])
        q = f"A shop sells {a1} items on Monday and {a2} items on Tuesday, each item for 50 rupees. How much money in total?"
        a = f"Items in total = {a1} + {a2} = {a1+a2}. Money = {a1+a2} x 50 = {(a1+a2)*50} rupees in total."
    new_examples.append(ex("v6_maths", q, a))

# 9) daily report: only given progress, never invent days/totals
for i in range(220):
    done = random.choice([1,2,3,4,5]); total = done + random.choice([1,2,3])
    topic = random.choice(["HTML basics","wiring practice","keyword research","knife skills","exercise form","camera settings","bookkeeping entries","lesson planning","pipe fitting","sewing practice","SEO audit","client assessment","menu planning","photo editing","network setup","sales pitch","patient care","soil testing","cloud basics","test cases","drawing practice","budget planning","first aid","content writing"])
    style = random.randrange(2)
    if style == 0:
        q = f"Give my daily report. Today I completed {done} of {total} tasks. I studied {topic}."
        a = (f"Daily report: you completed {done} of {total} tasks today. "
             f"You studied {topic}. {total-done} task(s) are still pending. "
             f"Good work, try to finish the pending task(s) tomorrow.")
    else:
        q = f"Meri daily report do. Aaj {total} tasks me se {done} complete kiye, {topic} parha."
        a = (f"Daily report: aaj aap ne {total} tasks me se {done} complete kiye. "
             f"Aap ne {topic} parha. {total-done} task(s) baqi hain. "
             f"Kal baqi task(s) complete karne ki koshish karein.")
    new_examples.append(ex("v6_report", q, a))

# 10) careful general facts (correct, no invented detail)
FACTS = [
 ("What is the capital of Japan?","The capital of Japan is Tokyo."),
 ("Is Mount Fuji in Tokyo?","No. Mount Fuji is not in Tokyo; it is about 100 km southwest of Tokyo, near the border of Shizuoka and Yamanashi prefectures."),
 ("What is the capital of Australia?","The capital of Australia is Canberra, not Sydney."),
 ("Which is the largest planet?","Jupiter is the largest planet in our solar system."),
 ("What is the capital of Canada?","The capital of Canada is Ottawa."),
 ("How many continents are there?","There are seven continents: Africa, Antarctica, Asia, Europe, North America, Oceania and South America."),
 ("What is the chemical symbol for gold?","The chemical symbol for gold is Au."),
 ("Who wrote Romeo and Juliet?","William Shakespeare wrote Romeo and Juliet."),
 ("What is the longest river in the world?","The Nile is generally considered the longest river in the world, about 6,650 km."),
 ("How many sides does a hexagon have?","A hexagon has six sides."),
 ("What is the capital of Pakistan?","The capital of Pakistan is Islamabad."),
 ("Which ocean is the largest?","The Pacific Ocean is the largest ocean."),
 ("At what temperature does water boil at sea level?","Water boils at 100 degrees Celsius at sea level."),
 ("How many minutes are in 2.5 hours?","2.5 hours = 2.5 x 60 = 150 minutes."),
 ("What is 15 percent of 200?","15 percent of 200 = 0.15 x 200 = 30."),
 ("Is the Great Wall of China visible from space with the naked eye?","No, that is a myth. The Great Wall is not visible from space with the naked eye."),
]
for i in range(240):
    q,a = FACTS[i % len(FACTS)]
    pre = random.choice(["","Quick question: ","Tell me, ","Please answer: ","General knowledge: "])
    new_examples.append(ex("v6_facts", pre+q, a))

# 11) Roman Urdu general chat (better quality, short correct answers)
for i in range(320):
    style = random.randrange(4)
    if style == 0:
        n = random.choice([2,3,5,7,10,12,15,20,25]); price = random.choice([40,50,60,80,100,120,150,200])
        q = f"Ek kilo aalu {price} rupay ka hai. {n} kilo kitne ke hon ge?"
        a = f"{n} x {price} = {n*price} rupay hon ge."
    elif style == 1:
        q,a = random.choice([
            ("Pakistan ka darul hukumat konsa hai?","Pakistan ka darul hukumat Islamabad hai."),
            ("Sab se bara planet konsa hai?","Sab se bara planet Jupiter hai."),
            ("Pani kitne degree par ubalta hai?","Pani 100 degree Celsius par ubalta hai."),
            ("Ek ghantay me kitne minute hotay hain?","Ek ghantay me 60 minute hotay hain.")])
    elif style == 2:
        q = random.choice(["Parhai me dil nahi lagta, kya karun?",
                           "Roz parhne ki aadat kaise banaun?"])
        a = ("Chhota target rakho: roz sirf 25 minute parho, phir 5 minute break lo. "
             "Phone door rakho aur ek hi topic par focus karo. Aadat ban jaye to waqt barha lena.")
    else:
        speed = random.choice([30,40,50,60,70,80]); hours = random.choice([2,3,4,5])
        q = f"Ek gaari {speed} km per ghanta chalti hai. {hours} ghantay me kitni door jayegi?"
        a = f"Faasla = {speed} x {hours} = {speed*hours} km jayegi."
    new_examples.append(ex("v6_roman", q, a))

# 12) link requests: never invent
for i in range(160):
    role_name = random.choice(list(R)); mod = random.choice(R[role_name][1])
    q = random.choice([
        f"Give me a YouTube link for {mod} in my {role_name} roadmap.",
        f"Send the best course link for {mod}."])
    a = ("I cannot verify a live link right now, so I will not invent one. "
         f"Search for '{mod} tutorial' and pick a specific video lesson on that exact topic, "
         "not a channel page or a website homepage. When search is available in the app, "
         "I will copy the exact topic video link for you.")
    new_examples.append(ex("v6_nolink", q, a))

# 13) goal + timeframe + extra requirements, daily hours/level NOT given:
# roadmap straight away with defaults (beginner, 2 hours daily). This is the
# exact 2026-12-22 online-test failure: "Make a Product Manager roadmap in
# 7 weeks, in English, with video links and hands-on practice." got
# "What do you want to learn or practise?" instead of a roadmap.
EXTRAS = ["in English, with video links and hands-on practice",
          "with video lessons and practice tasks",
          "in English with hands-on projects",
          "with videos, assignments and practice",
          "simple English, video links and practical work",
          "with study material, videos and hands-on practice",
          "in English, with free video lessons and practice",
          "with weekly practice tasks and video lectures"]
for i in range(900):
    role_name = random.choice(list(R))
    need = R[role_name][0]
    weeks = random.choice([7,8,10,12,16] if need > 200 else [4,6,7,8,10,12])
    style = random.randrange(5)
    if style == 0:
        q = f"Make a {role_name} roadmap in {weeks} weeks, {random.choice(EXTRAS)}."
        daily, level = 2, "beginner"
    elif style == 1:
        q = random.choice([
            f"I want to become a {role_name} in {weeks} weeks. Make my roadmap {random.choice(EXTRAS)}.",
            f"{role_name} roadmap bana do, {weeks} weeks me, {random.choice(EXTRAS)}."])
        daily, level = 2, "beginner"
    elif style == 2:
        level = random.choice(["beginner","intermediate"])
        q = f"Make a {role_name} roadmap in {weeks} weeks, {level} level, {random.choice(EXTRAS)}."
        daily = 2
    elif style == 3:
        daily = random.choice([1,1.5,2,3])
        q = (f"Make a {role_name} roadmap in {weeks} weeks, {fmt(daily)} hours daily, "
             f"{random.choice(EXTRAS)}.")
        level = "beginner"
    else:
        q = f"{role_name} ka roadmap {weeks} haftay me bana do, video links or practice ke sath."
        daily, level = 2, "beginner"
    rm = roadmap_json(role_name, modules_for(role_name,level), weeks, daily, level,
                      free=("free" in q))
    new_examples.append(ex("v6_partial_direct", q, J(rm)))
# the exact failed prompt, plus close variants
for q in ["Make a Product Manager roadmap in 7 weeks, in English, with video links and hands-on practice.",
          "Product Manager roadmap, 7 weeks, English, video links and hand practice.",
          "I want a Product Manager roadmap in 7 weeks with videos and practice tasks."]:
    rm = roadmap_json("Product Manager", modules_for("Product Manager","beginner"), 7, 2, "beginner")
    new_examples.append(ex("v6_partial_direct", q, J(rm)))

# ---------- assemble: filtered v5 + new v6 ----------
def roadmap_bad(text):
    """True if a roadmap JSON label is internally inconsistent."""
    t = text.strip()
    if not t.startswith("{"):
        return False
    try:
        o = json.loads(t)
    except Exception:
        return True
    s = o.get("summary", {})
    if s.get("daily_hours", 0) and float(s["daily_hours"]) > 12:
        return True
    phases = o.get("phases") or []
    if phases and s.get("timeframe_weeks"):
        if sum(p.get("duration_weeks",0) for p in phases) != s["timeframe_weeks"]:
            return True
        mods = [m for p in phases for m in p.get("modules",[])]
        ov = s.get("overview","")
        m = re.match(r"(\d+) modules", ov)
        if m and int(m.group(1)) != len(mods):
            return True
    return False

ASK_MISSING = re.compile(
    r"beginner, intermediate or expert|how much time can you study|"
    r"what is your current level|in how many weeks|how many weeks or months|"
    r"what do you want to learn|what do you want to practise|"
    r"how many hours (can you|do you)|daily time\?|your level\?", re.I)
HAS_TIMEFRAME = re.compile(r"\d+\s*(weeks?|months?|haft)", re.I)

def conflicting_ask(e):
    """Assistant asks for missing info although goal+timeframe were given.

    New rule (2026-12-22 Product Manager failure): goal + timeframe means
    make the roadmap straight away with defaults, never ask again.
    """
    a = e["messages"][-1]["content"]
    if a.strip().startswith("{"):
        return False
    if "what do you want to learn" in a.lower():
        return True
    if "?" not in a or not ASK_MISSING.search(a):
        return False
    user_text = " ".join(m["content"] for m in e["messages"] if m["role"] == "user")
    return bool(HAS_TIMEFRAME.search(user_text))

def load_v5(name):
    rows, dropped = [], 0
    for line in open(os.path.join(V5, name)):
        e = json.loads(line)
        a = e["messages"][-1]["content"]
        if "Are you ready" in a or roadmap_bad(a) or conflicting_ask(e):
            dropped += 1; continue
        # one consistent system rule in every example
        if e["messages"] and e["messages"][0]["role"] == "system":
            e["messages"][0]["content"] = SYSTEM
        rows.append(e)
    print(name, "kept", len(rows), "dropped", dropped)
    return rows

def key(e):
    return e["messages"][-2]["content"] + "||" + e["messages"][-1]["content"]

def main():
    os.makedirs(OUT, exist_ok=True)
    v5_train = load_v5("train.jsonl")
    v5_val = load_v5("val.jsonl")
    v5_test = load_v5("test.jsonl")

    # dedupe new examples, remove any overlap with v5
    seen = {key(e) for e in v5_train+v5_val+v5_test}
    uniq = []
    for e in new_examples:
        k = key(e)
        if k in seen: continue
        seen.add(k); uniq.append(e)
    random.shuffle(uniq)
    n_val = int(len(uniq)*0.07); n_test = int(len(uniq)*0.07)
    new_val, new_test, new_train = uniq[:n_val], uniq[n_val:n_val+n_test], uniq[n_val+n_test:]

    train = v5_train + new_train
    train_keys = {key(e) for e in train}
    val = [e for e in v5_val + new_val if key(e) not in train_keys]
    val_keys = {key(e) for e in val}
    test = [e for e in v5_test + new_test
            if key(e) not in train_keys and key(e) not in val_keys]
    random.shuffle(train); random.shuffle(val); random.shuffle(test)

    # unseen: held-out roles only, never trained
    unseen = []
    for role_name,(need,mods_str) in HELD_OUT.items():
        mods = [m.strip() for m in mods_str.split(";")]
        for i in range(20):
            weeks = random.choice(WEEKS); daily = random.choice([0.5,1,2,3])
            level = random.choice(["beginner","intermediate"])
            use = mods if level=="beginner" else mods[1:]
            rm = roadmap_json(role_name, use, weeks, daily, level)
            unseen.append(ex("v6_unseen", ask_roadmap(role_name,weeks,daily,level), J(rm)))

    for name, rows in [("train",train),("val",val),("test",test),("unseen_role",unseen)]:
        with open(os.path.join(OUT, name+".jsonl"),"w") as f:
            for e in rows:
                f.write(json.dumps(e, ensure_ascii=False)+"\n")
        print(name, len(rows), dict(collections.Counter(e["kind"] for e in rows)))
    print("trained roles:", len(R), "held-out roles:", len(HELD_OUT))

if __name__ == "__main__":
    main()
