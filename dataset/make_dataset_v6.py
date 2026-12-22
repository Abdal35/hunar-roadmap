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

# --- expansion roles (2026-12-22: 79 -> 119 categories) ---
EXTRA_ROLES = [
    ("Web Developer", 240, "HTML and Semantic Page Structure;CSS Layouts and Responsive Design;JavaScript Fundamentals and DOM Manipulation;Frontend Frameworks and Component Building;Backend APIs and Databases;Deployment Testing and Portfolio Projects"),
    ("Data Analyst", 200, "Excel for Data Cleaning and Analysis;SQL Queries and Data Extraction;Statistics for Business Decisions;Python with Pandas for Data Analysis;Data Visualisation and Dashboards;Reporting Insights and Case Studies"),
    ("UI UX Designer", 180, "Design Principles and Visual Hierarchy;User Research and Persona Building;Wireframing and Information Architecture;Figma Interface Design;Prototyping and Usability Testing;Design Systems and Portfolio Presentation"),
    ("Python Developer", 220, "Python Syntax and Problem Solving;Functions Modules and File Handling;Object Oriented Programming in Python;APIs and Database Connectivity;Web Frameworks with Flask or Django;Testing Deployment and Real Projects"),
    ("Machine Learning Engineer", 320, "Python and Mathematics for Machine Learning;Data Preparation and Feature Engineering;Supervised Learning Algorithms;Unsupervised Learning and Model Evaluation;Deep Learning with Neural Networks;Model Deployment and MLOps Basics"),
    ("Cybersecurity Analyst", 280, "Networking and Operating System Fundamentals;Security Principles and Threat Types;Vulnerability Assessment and Scanning;Security Monitoring and Log Analysis;Incident Response and Forensics Basics;Security Policies and Certification Preparation"),
    ("Data Scientist", 300, "Statistics and Probability Foundations;Python for Data Science;Data Wrangling and Exploratory Analysis;Machine Learning Modelling;Big Data Tools and Cloud Basics;Experimentation Storytelling and Capstone Project"),
    ("System Administrator", 240, "Computer Hardware and Operating Systems;Linux Administration Essentials;Windows Server and User Management;Networking Services and Troubleshooting;Backup Security and Patch Management;Virtualisation Monitoring and Documentation"),
    ("Digital Marketer", 140, "Digital Marketing Foundations and Audience Research;Content Marketing and Copy Basics;Social Media Advertising Campaigns;Search Engine Optimisation Fundamentals;Email Marketing and Lead Generation;Analytics Reporting and Campaign Optimisation"),
    ("Accountant", 200, "Bookkeeping Principles and Double Entry;Chart of Accounts and Journal Entries;Financial Statements Preparation;Taxation Basics and Compliance;Accounting Software and Spreadsheets;Auditing Basics and Financial Analysis"),
    ("Office Administrator", 100, "Office Procedures and Professional Communication;Document Filing and Records Management;Scheduling Meetings and Calendar Management;Business Correspondence and Report Writing;Office Software and Data Management;Customer Handling and Office Coordination"),
    ("Retail Store Manager", 120, "Retail Operations and Store Layout;Inventory Control and Stock Management;Customer Service and Sales Techniques;Staff Supervision and Shift Planning;Cash Handling and Point of Sale Systems;Merchandising Promotions and Performance Reports"),
    ("Import Export Officer", 140, "International Trade Fundamentals;Import and Export Documentation;Customs Procedures and Duties;Shipping Logistics and Freight Handling;Trade Finance and Payment Methods;Compliance Risk and Supplier Coordination"),
    ("Data Entry Operator", 80, "Keyboard Typing Speed and Accuracy;Computer Fundamentals and File Management;Spreadsheet Data Entry and Formatting;Database Entry and Record Updating;Data Verification and Error Checking;Confidentiality and Productivity Techniques"),
    ("Mason", 160, "Masonry Tools Materials and Safety;Measurement Levelling and Layout;Brick and Block Laying Techniques;Mortar Mixing and Plastering;Concrete Work and Formwork Basics;Finishing Repairs and Site Estimation"),
    ("Tile Setter", 120, "Tile Types Tools and Safety;Surface Preparation and Measurement;Tile Cutting and Layout Planning;Adhesive Application and Tile Fixing;Grouting Sealing and Finishing;Repair Work and Cost Estimation"),
    ("Aluminium Fabricator", 140, "Aluminium Profiles Tools and Safety;Measurement Cutting and Marking;Drilling Joining and Assembly Techniques;Doors Windows and Partition Fabrication;Glass Fitting and Hardware Installation;Finishing Quality Checks and Estimation"),
    ("Generator Technician", 160, "Electrical Fundamentals and Safety;Generator Components and Working Principles;Engine Maintenance and Fuel Systems;Alternator and Control Panel Servicing;Fault Diagnosis and Repair Procedures;Load Testing and Preventive Maintenance"),
    ("Elevator Technician", 200, "Mechanical and Electrical Safety;Elevator Components and System Types;Installation and Alignment Procedures;Control Systems and Wiring Basics;Inspection Testing and Troubleshooting;Preventive Maintenance and Safety Compliance"),
    ("Motor Winding Technician", 140, "Electrical Principles and Workshop Safety;Motor Types and Construction;Dismantling Inspection and Fault Finding;Coil Winding and Insulation Techniques;Reassembly Testing and Balancing Basics;Maintenance Records and Customer Estimation"),
    ("Midwife", 280, "Anatomy and Reproductive Health;Antenatal Care and Pregnancy Monitoring;Normal Labour and Delivery Care;Postnatal Care for Mother and Newborn;Complications Recognition and Referral;Family Planning Counselling and Record Keeping"),
    ("Nutritionist", 200, "Human Nutrition and Food Science;Dietary Assessment and Body Measurements;Meal Planning for Different Age Groups;Nutrition in Disease Management;Food Safety and Hygiene;Client Counselling and Follow Up Planning"),
    ("Radiographer", 240, "Human Anatomy and Medical Terminology;Radiation Physics and Safety Protection;X-Ray Equipment and Positioning Techniques;Image Quality and Processing;CT and Special Procedures Basics;Patient Care Ethics and Record Management"),
    ("Operation Theatre Technician", 200, "Hospital Safety and Infection Control;Operation Theatre Setup and Sterilisation;Surgical Instruments and Equipment Handling;Anaesthesia Assistance Basics;Patient Preparation and Positioning;Post Operative Care and Waste Disposal"),
    ("Community Health Worker", 120, "Community Health and Disease Prevention;Maternal and Child Health Basics;Immunisation and Nutrition Awareness;Hygiene Sanitation and Safe Water;Health Screening and Referral Procedures;Health Education and Community Record Keeping"),
    ("Video Editor", 140, "Video Editing Concepts and Storytelling;Editing Software Interface and Workflow;Cutting Transitions and Timeline Techniques;Audio Editing and Sound Design;Colour Correction and Motion Graphics Basics;Exporting Formats and Portfolio Projects"),
    ("Graphic Designer", 160, "Design Principles Colour and Typography;Drawing and Visual Composition;Vector Illustration Tools;Photo Editing and Image Retouching;Brand Identity and Print Layout Design;Portfolio Building and Client Presentation"),
    ("Content Creator", 120, "Content Planning and Audience Research;Script Writing and Storytelling;Camera Handling and Lighting Basics;Video Shooting and Audio Recording;Editing Captions and Thumbnails;Publishing Analytics and Audience Engagement"),
    ("Voice Over Artist", 100, "Voice Care and Breathing Techniques;Diction Pronunciation and Pace Control;Script Reading and Character Voices;Microphone Technique and Home Recording;Audio Editing and Noise Removal;Demo Reel Building and Client Auditions"),
    ("Calligrapher", 100, "Calligraphy Tools and Letter Forms;Basic Strokes and Hand Control;Alphabet Styles and Spacing;Word Composition and Layout Design;Decorative Techniques and Colour Use;Commissioned Work and Portfolio Presentation"),
    ("Fish Farmer", 120, "Aquaculture Basics and Fish Species;Pond Construction and Water Quality;Fish Stocking and Feeding Management;Disease Prevention and Health Monitoring;Harvesting Handling and Storage;Marketing Records and Farm Economics"),
    ("Mushroom Farmer", 80, "Mushroom Varieties and Growing Conditions;Substrate Preparation and Sterilisation;Spawning and Incubation Management;Fruiting Humidity and Temperature Control;Harvesting Packaging and Storage;Sales Hygiene and Farm Record Keeping"),
    ("Hydroponics Grower", 120, "Hydroponics Principles and System Types;Nutrient Solutions and pH Management;Seed Germination and Transplanting;Lighting Temperature and Humidity Control;Pest Disease and Root Health Management;Harvesting Marketing and System Maintenance"),
    ("Livestock Farmer", 140, "Livestock Breeds and Animal Selection;Housing Sheds and Farm Layout;Feeding Nutrition and Fodder Management;Animal Health Vaccination and Disease Control;Breeding and Young Animal Care;Milk Meat Marketing and Farm Records"),
    ("Teacher", 160, "Teaching Principles and Classroom Management;Lesson Planning and Learning Objectives;Subject Delivery and Questioning Techniques;Student Assessment and Feedback Methods;Inclusive Teaching and Student Support;Professional Ethics and Reflective Practice"),
    ("Montessori Teacher", 140, "Montessori Philosophy and Child Development;Prepared Environment and Classroom Setup;Practical Life and Sensorial Activities;Language and Mathematics Materials;Observation and Individual Learning Plans;Parent Communication and Classroom Management"),
    ("Language Instructor", 160, "Language Teaching Methods and Learner Levels;Grammar and Vocabulary Instruction;Listening and Speaking Practice Design;Reading and Writing Skill Development;Lesson Planning and Classroom Activities;Assessment Feedback and Learner Motivation"),
    ("Driving Instructor", 100, "Road Safety Rules and Traffic Laws;Vehicle Controls and Pre Drive Checks;Basic Driving Manoeuvres and Parking;Defensive Driving and Hazard Awareness;Teaching Techniques and Learner Assessment;Test Preparation and Professional Conduct"),
    ("Sports Coach", 160, "Coaching Principles and Athlete Development;Fitness Conditioning and Warm Up Design;Sport Specific Skills and Techniques;Training Plans and Periodisation;Injury Prevention and First Aid Basics;Match Strategy Motivation and Performance Review"),
    ("Social Worker", 180, "Social Work Principles and Ethics;Human Behaviour and Community Needs;Case Assessment and Intervention Planning;Counselling and Communication Skills;Child Protection and Family Support;Community Resources Reporting and Advocacy"),
]
for _n,_h,_m in EXTRA_ROLES:
    role(_n,_h,_m)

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

FINAL_PROJECTS = [
 "Complete one real {r} project and add it to your portfolio.",
 "Finish with one practical {r} project you can show to an employer or client.",
 "Build one complete {r} project from start to finish and keep the result as proof of your skill.",
 "Do one real-world {r} task on your own and write down what you learned from it.",
 "End the plan with a small {r} project that uses every module you studied."]
NEXT_STEPS = [
 "Which module do you want in detail? Tell me its name or number.",
 "Tell me a module name and I will break it into daily tasks with resources.",
 "Say the word and I will start with module 1 in detail, day by day.",
 "Which part should we open first? I can give daily topics, videos and practice for it."]
PHASE_WHY = [["Learn the needed skills in order.","Start with the basics so later topics are easy.","Build a strong base first."],
             ["Build on the previous phase.","Now go deeper and connect the skills.","Turn the basics into stronger skill."],
             ["Apply everything in real work.","Finish with practice and a real project.","Use all modules together like in a real job."]]

def roadmap_json(role_name, modules, weeks, daily, level, free=False, req=""):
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
            "why":random.choice(PHASE_WHY[min(pi,2)]),
            "duration_weeks":pw,
            "modules":[{"id":f"{pi+1}.{i+1}","name":m,
                        "why":random.choice(WHY+[f"{m} is used in real {role_name} work almost every day.",
                                                  f"Without {m}, the later modules will be hard to follow."]),
                        "duration_days":days[i]} for i,m in enumerate(chunk)]})
    total_hours = weeks*7*daily
    overview = f"{n} modules in order, about {fmt(total_hours)} hours in total."
    if free:
        overview = (f"{n} modules in order, about {fmt(total_hours)} hours in total, "
                    f"using free resources only.")
    if req:
        overview = overview[:-1] + f", with {req}."
    out = {"summary":{"goal":role_name,"level":level,"daily_hours":daily,
                      "timeframe_weeks":weeks,"overview":overview},
           "prerequisites":[{"name":"Basic computer use","why":"You will practise and search resources on a computer or phone.",
                             "already_known": level != "beginner"}],
           "phases":phases,
           "final_project":random.choice(FINAL_PROJECTS).format(r=role_name),
           "next_steps":random.choice(NEXT_STEPS)}
    assert sum(p["duration_weeks"] for p in phases) == weeks
    assert sum(m["duration_days"] for p in phases for m in p["modules"]) == weeks*7
    assert overview.startswith(f"{n} modules")
    return out

def daily_label(daily, minutes_ok=True):
    if minutes_ok and daily in (0.25,0.5,0.75,1.5) and random.random()<0.7:
        return f"{fmt(daily*60)} minutes"
    return f"{fmt(daily)} hour" + ("" if daily==1 else "s")

REQUIREMENTS = [
 ("video lessons and hands-on practice", "video lessons and hands-on practice"),
 ("video links and assignments", "video links and assignments"),
 ("hands-on projects", "hands-on projects"),
 ("only theory first, practice later", "theory first and practice later"),
 ("exam preparation", "exam preparation"),
 ("daily practice tasks", "daily practice tasks"),
 ("simple English explanations", "simple English explanations"),
 ("a final project", "a final project"),
]
def ask_roadmap(role_name, weeks, daily, level, free=False, roman=False, req=""):
    dl = daily_label(daily)
    if roman:
        dl_r = dl.replace("minutes","minute").replace("hours","ghantay").replace("hour","ghanta")
        if daily == 0.5 and random.random() < 0.4:
            dl_r = "aadha ghanta"
        base = random.choice([
            f"Mujhe {role_name} banna hai. Roz {dl_r} de sakta hun, {weeks} weeks me roadmap bana do. Level {level} hai.",
            f"{role_name} ka roadmap bana do, {weeks} haftay, roz {dl_r}, level {level}.",
            f"Main {role_name} seekhna chahta hun. Mere paas {weeks} haftay hain aur roz {dl_r} milta hai. Level {level} hai, roadmap bana do.",
            f"{role_name} banne ka plan bana do. {weeks} weeks ka time hai, roz {dl_r} parh sakta hun, level {level}.",
            f"Salam, mujhe {role_name} ka roadmap chahiye. Roz {dl_r}, kul {weeks} haftay, level {level}.",
            f"{weeks} hafton me {role_name} kaise banun? Roz {dl_r} de sakta hun, level {level} hai. Roadmap bana do."])
        if req:
            base += f" Video links aur practice bhi shamil karna." if "video" in req else f" {req} bhi shamil karna."
        if free:
            base += " Sirf free resources use karna."
        return base
    # sometimes say months instead of weeks (12 weeks = 3 months etc.)
    tf = f"{weeks//4} months" if weeks % 4 == 0 and weeks >= 8 and random.random() < 0.25 else f"{weeks} weeks"
    base = random.choice([
        f"I want to become a {role_name}. I can study {dl} daily for {tf}. Level: {level}. Make my roadmap.",
        f"Goal: {role_name}\nDaily time: {dl}\nTime frame: {tf}\nLevel: {level}",
        f"make a roadmap for {role_name.lower()}, {tf}, {dl} a day, {level} level",
        f"Please make a {role_name} roadmap. I have {tf} and {dl} every day. I am at {level} level.",
        f"I want a {role_name} roadmap in {tf}. Daily time {dl}, level {level}, I know nothing yet.",
        f"Can you build a learning plan for {role_name}? I have {tf}, {dl} per day, and I am at {level} level.",
        f"My goal is to work as a {role_name}. Give me a step-by-step roadmap for {tf} with {dl} of study daily. Level: {level}.",
        f"Roadmap please: {role_name}, {tf}, {dl} daily, {level}.",
        f"I am planning to become a {role_name} in {tf}. I can give {dl} every day. My level is {level}. What should I learn first?",
        f"Hi, I need a {role_name} roadmap. Time available: {tf}. Daily study: {dl}. Level: {level}.",
        f"Help me become a {role_name}. I will study {dl} a day for {tf} and I am at {level} level.",
        f"Create a {tf} roadmap to become a {role_name} for a {level} learner studying {dl} daily."])
    if req:
        base += random.choice([f" Include {req}.", f" I want {req}.", f" Please add {req}."])
    if free:
        base += random.choice([" Use free resources only."," Only free resources please.",
                               " I cannot pay for courses, free resources only."])
    return base

def modules_for(role_name, level, source=R):
    mods = source[role_name][1]
    return {"beginner":mods, "intermediate":mods[1:], "expert":mods[3:]}[level]

new_examples = []
WEEKS = [3,4,5,6,7,8,9,10,12,14,16,20]
DAILY = [0.25,0.5,0.75,1,1.5,2,3,4]

# 1) diverse category roadmaps: many roles, few each
for role_name,(need,mods) in R.items():
    for i in range(168):
        level = random.choice(["beginner","beginner","intermediate","expert"])
        weeks = random.choice([w for w in WEEKS if w*7*4 >= need*0.5] or [20])
        # pick daily so plan is feasible or tight-but-possible (>=50% of need)
        need_lvl = need * {"beginner":1.0,"intermediate":0.6,"expert":0.35}[level]
        opts = [d for d in DAILY if d*weeks*7 >= need_lvl*0.5]
        daily = random.choice(opts) if opts else 4
        free = random.random() < 0.18
        roman = random.random() < 0.22
        req = random.choice(REQUIREMENTS)[0] if random.random() < 0.45 else ""
        rm = roadmap_json(role_name, modules_for(role_name,level), weeks, daily, level, free, req)
        new_examples.append(ex("v6_roadmap", ask_roadmap(role_name,weeks,daily,level,free,roman,req), J(rm)))

# 2) small-category direct roadmap (Fitness/SEO type failures): complete info -> roadmap, no "ready?"
SMALL = ["Fitness Trainer","SEO Specialist","Customer Support Specialist","Security Guard",
         "Makeup Artist","Baker","Copywriter","Social Media Manager","Event Planner",
         "Child Care Worker","Gardener","Painter Artist"]
for role_name in SMALL:
    for i in range(70):
        weeks = random.choice([4,6,8,12]); daily = random.choice([0.5,1,1.5,2])
        level = random.choice(["beginner","intermediate"])
        rm = roadmap_json(role_name, modules_for(role_name,level), weeks, daily, level)
        new_examples.append(ex("v6_direct", ask_roadmap(role_name,weeks,daily,level), J(rm)))

# 3) minutes strict: 15/30/45/90 minutes -> correct daily_hours, free resources
for i in range(2450):
    while True:
        role_name = random.choice(list(R))
        daily = random.choice([0.25,0.5,0.5,0.75,1.5])
        weeks = random.choice([6,8,10,12,16,20]); level = "beginner"
        if daily*weeks*7 >= R[role_name][0]*0.5:
            break
    free = random.random() < 0.5
    rm = roadmap_json(role_name, modules_for(role_name,level), weeks, daily, level, free)
    q = (f"I want to become a {role_name}. I can give {fmt(daily*60)} minutes a day for "
         f"{weeks} weeks. Level beginner." + (" Free resources only." if free else ""))
    new_examples.append(ex("v6_minutes", q, J(rm)))

# 4) tight-but-possible: no warning, roadmap straight away
for i in range(1300):
    role_name = random.choice([r for r,(h,_) in R.items() if h <= 180])
    need = R[role_name][0]
    weeks = random.choice([4,6,8])
    daily = random.choice([d for d in [1,1.5,2,3] if need*0.5 <= d*weeks*7 < need] or [2])
    rm = roadmap_json(role_name, modules_for(role_name,"beginner"), weeks, daily, "beginner")
    new_examples.append(ex("v6_tight", ask_roadmap(role_name,weeks,daily,"beginner"), J(rm)))

# 5) truly unrealistic: warn with numbers, suggest realistic time
for i in range(750):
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
for i in range(1300):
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
        weeks = random.choice([w for w in [6,8,10,12,16,20] if 2*w*7 >= R[role_name][0]*0.5] or [20])
        q = f"Make a {role_name} roadmap for {weeks} weeks."
        a = J(roadmap_json(role_name, modules_for(role_name,"beginner"), weeks, 2, "beginner"))
    else:
        daily = random.choice([1,2,3])
        q = f"I want a {role_name} roadmap, {daily} hours daily, beginner level."
        a = ("Noted: beginner level and "
             f"{daily} hours daily. In how many weeks do you want to finish the roadmap?")
    new_examples.append(ex("v6_missing", q, a))

# 7) goal change to/from new categories
for i in range(2050):
    old, new = random.sample(list(R), 2)
    daily = random.choice([1,2,3])
    weeks = random.choice([w for w in [6,8,10,12,16,20] if daily*w*7 >= R[new][0]*0.5] or [20])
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
for i in range(5200):
    role_name = random.choice(list(R))
    need = R[role_name][0]
    weeks = random.choice([w for w in [4,6,7,8,10,12,14,16,20] if 2*w*7 >= need*0.5] or [20])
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


# ---------- expansion: general queries, reasoning, advice, roadmap QA ----------
# Goal: model samajh kar jawab de, ready-made script nahi. Har jawab prompt
# ke numbers/topic/problem ke hisab se banta hai, wording vary hoti hai.
NAMES = ["Ali","Fatima","Ahmed","Ayesha","Bilal","Maryam","Usman","Zainab","Hassan","Hira",
         "Omar","Noor","Hamza","Iqra","Shahid","Sana","Imran","Mahnoor","Talha","Amna"]
CITIES = ["Lahore","Karachi","Islamabad","Faisalabad","Multan","Rawalpindi","Peshawar","Quetta","Sialkot","Hyderabad"]

# 14) maths / reasoning, bohat zyada combinations, har jawab hisaab ke sath
ITEMS = [("notebook","notebooks",80,600),("pen","pens",20,250),("mango","mangoes",100,900),
         ("shirt","shirts",500,3500),("chair","chairs",1500,9000),("toy car","toy cars",300,2500),
         ("water bottle","water bottles",150,1200),("school bag","school bags",800,4500),
         ("egg","eggs",25,60),("orange","oranges",40,200),("kilogram of rice","kilograms of rice",180,420),
         ("kilogram of gandum flour","kilograms of gandum flour",120,260)]
for i in range(4600):
    style = random.randrange(10)
    name = random.choice(NAMES)
    if style == 0:
        item, items, lo, hi = random.choice(ITEMS)
        n = random.randint(2, 40); price = random.randrange(lo, hi+1, 5)
        paid = ((n*price)//500 + 1) * 500
        q = random.choice([
            f"{name} buys {n} {items} at {price} rupees each and pays with {paid} rupees. How much change will {name} get?",
            f"Ek {item} {price} rupay ka hai. {name} ne {n} {items} liye aur {paid} rupay diye. Kitne paisay wapas milenge?"])
        if "Ek " in q:
            a = f"Kul qeemat = {n} x {price} = {n*price} rupay. Wapas = {paid} - {n*price} = {paid-n*price} rupay."
        else:
            a = f"Total cost = {n} x {price} = {n*price} rupees. Change = {paid} - {n*price} = {paid-n*price} rupees."
    elif style == 1:
        speed = random.choice([25,30,35,40,45,50,55,60,65,70,75,80,90,100,110])
        hours = random.choice([1.5,2,2.5,3,3.5,4,4.5,5,6,7,8])
        city = random.choice(CITIES)
        q = random.choice([
            f"A bus travels towards {city} at {speed} km/h for {fmt(hours)} hours. How far does it go in total?",
            f"If a train moves at {speed} km per hour, how many kilometres will it cover in {fmt(hours)} hours?"])
        a = random.choice([
            f"Distance = speed x time = {speed} x {fmt(hours)} = {fmt(speed*hours)} km in total.",
            f"Multiply the speed by the time: {speed} x {fmt(hours)} = {fmt(speed*hours)} kilometres."])
    elif style == 2:
        total = random.choice([200,250,300,400,500,600,800,1000,1200,1500,2000,2500,5000])
        pct = random.choice([5,10,12,15,20,25,30,40,50,60,75,80,90])
        q = random.choice([
            f"What is {pct} percent of {total}?",
            f"A shop gives {pct}% discount on a {total} rupee item. How many rupees is the discount?"])
        a = f"{pct}% of {total} = {total} x {pct}/100 = {fmt(total*pct/100)}" + (" rupees discount." if "discount" in q else ".")
    elif style == 3:
        daily = random.choice([0.5,1,1.5,2,2.5,3,4]); weeks = random.choice([2,3,4,5,6,8,10,12,16])
        subject = random.choice(["English","maths","science","computer skills","drawing","Urdu grammar"])
        q = f"{name} studies {subject} for {fmt(daily)} hours daily for {weeks} weeks. How many hours is that in total?"
        a = f"{weeks} weeks = {weeks*7} days. Total study = {weeks*7} x {fmt(daily)} = {fmt(weeks*7*daily)} hours."
    elif style == 4:
        marks = [random.randint(35,100) for _ in range(random.choice([3,4,5,6]))]
        q = f"{name} got these marks: {', '.join(map(str,marks))}. What is the total and the average?"
        a = (f"Total = {' + '.join(map(str,marks))} = {sum(marks)}. "
             f"Average = {sum(marks)} / {len(marks)} = {fmt(round(sum(marks)/len(marks),2))}.")
    elif style == 5:
        a1 = random.randint(3,30); a2 = random.randint(2,25); each = random.choice([20,25,40,50,60,75,100,120])
        q = (f"A shop sells {a1} items in the morning and {a2} items in the evening. "
             f"Each item costs {each} rupees. How much money does the shop make in total?")
        a = f"Items in total = {a1} + {a2} = {a1+a2}. Money = {a1+a2} x {each} = {(a1+a2)*each} rupees."
    elif style == 6:
        length = random.randint(3,40); width = random.randint(2,30)
        q = random.choice([
            f"A rectangular room is {length} metres long and {width} metres wide. What is its area and perimeter?",
            f"Find the area and perimeter of a rectangle with length {length} m and width {width} m."])
        a = (f"Area = length x width = {length} x {width} = {length*width} square metres. "
             f"Perimeter = 2 x ({length} + {width}) = {2*(length+width)} metres.")
    elif style == 7:
        start = random.randint(6,25); step = random.choice([2,3,4,5,6,7,9,10])
        seq = [start + step*k for k in range(4)]
        q = f"What is the next number in this sequence: {', '.join(map(str,seq))}, ?"
        a = f"Each number increases by {step}, so the next number is {seq[-1]} + {step} = {seq[-1]+step}."
    elif style == 8:
        hours = random.choice([1.5,2.5,3.5,4.5,5.5,6.5,7.5,8.5,12,24,36,48])
        q = random.choice([
            f"How many minutes are there in {fmt(hours)} hours?",
            f"Convert {fmt(hours)} hours into minutes."])
        a = f"1 hour = 60 minutes, so {fmt(hours)} hours = {fmt(hours)} x 60 = {fmt(hours*60)} minutes."
    else:
        save = random.choice([100,200,250,300,400,500,750,1000,1500,2000])
        months = random.choice([3,4,5,6,8,9,10,12,18,24])
        q = random.choice([
            f"{name} saves {save} rupees every month. How much will {name} save in {months} months?",
            f"{name} har mahina {save} rupay bachata hai. {months} mahinon me kitni bachat hogi?"])
        a = (f"Bachat = {save} x {months} = {save*months} rupay." if "har mahina" in q
             else f"Total saving = {save} x {months} = {save*months} rupees.")
    new_examples.append(ex("v6_maths2", q, a))

# 15) study / life advice, problem ke hisab se jawab
SUBJECTS = ["maths","English","physics","chemistry","biology","computer science","Urdu","history",
            "geography","accounting","economics","Islamic studies","programming","drawing"]
PROBLEMS = [
 ("I forget everything after a few days",
  "revise the same topic after 1 day, then after 3 days, then after a week; short revision beats re-reading everything"),
 ("I cannot focus for long",
  "study in 25-minute blocks with a 5-minute break, and keep your phone in another room during each block"),
 ("the book language feels too hard",
  "first read a simple summary of the chapter, learn the difficult words, then read the book slowly with examples"),
 ("I have very little time every day",
  "use your short time for only one topic, and end each session by writing three lines about what you learned"),
 ("I get nervous in exams",
  "practise with past-paper questions under a timer at home, so the exam hall feels familiar"),
 ("I understand in class but cannot solve questions alone",
  "after each lesson, solve two questions without looking at the solution, then check where you got stuck"),
 ("I keep delaying my study",
  "fix a small daily start time and begin with the easiest task; starting is the hard part, not studying"),
 ("there is too much syllabus and I do not know where to start",
  "list all chapters, mark the high-weight topics first, and finish those before the small topics"),
]
for i in range(2850):
    subject = random.choice(SUBJECTS)
    problem, fix = random.choice(PROBLEMS)
    minutes = random.choice([20,30,45,60,90,120])
    days = random.choice([7,10,14,21,30,45,60])
    roman = random.random() < 0.3
    if roman:
        q = random.choice([
            f"Mujhe {subject} me masla hai: {problem.lower()}. Roz {minutes} minute milte hain. Kya karun?",
            f"{subject} ki parhai ke liye mashwara do. Masla ye hai ke {problem.lower()}."])
        a = (f"{subject.capitalize()} ke liye ye tareeqa apnao: {fix}. Roz {minutes} minute isi par lagao "
             f"aur {days} din baad apni progress check karo. Chhota lekin roz ka kaam, kabhi kabhi ke lambay "
             f"kaam se behtar hota hai.")
    else:
        q = random.choice([
            f"I have a problem with {subject}: {problem.lower()}. I get {minutes} minutes daily. What should I do?",
            f"How can I improve in {subject}? My problem is that {problem.lower()}.",
            f"Give me a study plan for {subject}. I have {days} days and {minutes} minutes a day, and {problem.lower()}."])
        a = (f"For {subject}, do this: {fix}. Use your {minutes} minutes daily only for this, "
             f"and check your progress after {days} days. Small daily work beats long study once in a while.")
    new_examples.append(ex("v6_advice", q, a))

# 16) roadmap QA: module detail, next step, practice (role/module ke hisab se)
for i in range(3050):
    role_name = random.choice(list(R))
    mods = R[role_name][1]
    idx = random.randrange(len(mods)); mod = mods[idx]
    style = random.randrange(5)
    if style == 0:
        q = random.choice([f"In my {role_name} roadmap, what will I learn in {mod}?",
                           f"Explain the {mod} module of the {role_name} roadmap in simple words."])
        a = (f"In {mod} you learn the main ideas and skills of that topic step by step, "
             f"starting from the basics. It comes {'first' if idx==0 else 'after ' + mods[idx-1]} in the "
             f"{role_name} roadmap, so finish the earlier modules first. End this module with one small "
             f"practice task to check that you can actually use it.")
    elif style == 1:
        nxt = mods[idx+1] if idx+1 < len(mods) else "a final project that uses all modules"
        q = f"I finished {mod} in my {role_name} roadmap. What should I learn next?"
        a = (f"Well done. Next in your {role_name} roadmap is {nxt}. "
             f"Before moving on, revise {mod} for one short session and save your practice work, "
             f"then start {nxt} from its basics.")
    elif style == 2:
        q = f"Give me a practice task for {mod} ({role_name})."
        a = random.choice(PRACTICE) + f" For {mod}, keep the task small and real, and note two mistakes you made and how you fixed them."
    elif style == 3:
        days = random.choice([3,5,7,10,14])
        q = f"How many days should I give to {mod} if I study {random.choice([1,2,3])} hours daily?"
        a = (f"Give {mod} about {days} days at that pace. Spend the first part learning the basics, "
             f"the middle part practising, and the last day revising and doing one small task. "
             f"If a topic still feels hard, add two extra days instead of rushing.")
    else:
        q = random.choice([f"Is {mod} difficult for a beginner in {role_name}?",
                           f"{mod} mushkil hai kya {role_name} ke beginner ke liye?"])
        a = (f"{mod} looks hard only at the start. Learn it in small parts, practise each part the same day, "
             f"and do not jump to advanced topics early. Most beginners manage it with daily practice."
             if "mushkil" not in q else
             f"{mod} shuru me mushkil lagta hai, lekin chhotay hisson me seekho aur har hissa usi din practice karo. "
             f"Roz ki practice se beginner bhi isay seekh leta hai.")
    new_examples.append(ex("v6_roadmap_qa", q, a))

# 17) roadmap update: daily time / timeframe / requirement change
for i in range(2250):
    role_name = random.choice(list(R)); need = R[role_name][0]
    style = random.randrange(3)
    if style == 0:
        daily = random.choice([0.5,1,1.5,2,3,4])
        weeks = random.choice([w for w in [6,8,10,12,16,20] if daily*w*7 >= need*0.5] or [20])
        q = random.choice([
            f"Update my {role_name} roadmap: now I can study {fmt(daily)} hours daily and I want to finish in {weeks} weeks. Beginner level.",
            f"Mera {role_name} roadmap update kar do. Ab roz {fmt(daily)} ghantay de sakta hun, {weeks} weeks me khatam karna hai."])
    elif style == 1:
        daily = 2
        weeks = random.choice([w for w in [8,10,12,16,20,24] if daily*w*7 >= need*0.5] or [24])
        q = f"My {role_name} roadmap is too fast. Slow it down to {weeks} weeks, 2 hours daily, beginner."
    else:
        daily = random.choice([2,3]); weeks = random.choice([w for w in [8,12,16,20] if daily*w*7 >= need*0.5] or [20])
        q = (f"Update my {role_name} roadmap to {weeks} weeks and {daily} hours daily. "
             f"Add video lessons and hands-on practice this time.")
    rm = roadmap_json(role_name, modules_for(role_name,"beginner"), weeks, daily, "beginner",
                      req=("video lessons and hands-on practice" if "video" in q else ""))
    new_examples.append(ex("v6_update", q, J(rm)))

# 18) career comparison, dono roles ke asal modules par
for i in range(1450):
    r1, r2 = random.sample(list(R), 2)
    interest = random.choice(["working with people","working with computers","working with my hands",
                              "starting my own work","a stable office job","creative work"])
    q = random.choice([
        f"Should I become a {r1} or a {r2}? I like {interest}.",
        f"{r1} aur {r2} me se konsa behtar hai? Mujhe {interest} pasand hai."])
    a = (f"Both are good, the choice depends on your interest. A {r1} mainly learns "
         f"{R[r1][1][0].lower()}, {R[r1][1][2].lower()} and {R[r1][1][4].lower()}, and usually needs about "
         f"{R[r1][0]} hours to reach beginner level. A {r2} learns {R[r2][1][0].lower()}, "
         f"{R[r2][1][2].lower()} and {R[r2][1][4].lower()}, about {R[r2][0]} hours. "
         f"Since you like {interest}, pick the one whose daily work matches that, and tell me your "
         f"daily time and time frame and I will make that roadmap.")
    new_examples.append(ex("v6_compare", q, a))

# 19) exam / subject study plans with correct day maths
for i in range(1750):
    subject = random.choice(SUBJECTS); days = random.choice([7,10,14,15,21,30,45,60])
    daily = random.choice([1,1.5,2,3,4]); chapters = random.choice([4,5,6,8,10,12])
    per = round(days/chapters, 1)
    roman = random.random() < 0.3
    if roman:
        q = f"Mere {subject} ke exam me {days} din baqi hain, {chapters} chapters hain. Roz {fmt(daily)} ghantay parh sakta hun. Plan bana do."
        a = (f"{days} din me {chapters} chapters ka matlab hai har chapter ko takreeban {fmt(per)} din. "
             f"Roz {fmt(daily)} ghantay me pehle mushkil chapters khatam karo, aakhri 2 din sirf revision aur "
             f"past paper ke liye rakho. Kul parhai {fmt(days*daily)} ghantay hogi.")
    else:
        q = f"My {subject} exam is in {days} days and there are {chapters} chapters. I can study {fmt(daily)} hours daily. Make a plan."
        a = (f"{chapters} chapters in {days} days means about {fmt(per)} days per chapter. "
             f"Use your {fmt(daily)} hours daily on the hard chapters first, and keep the last 2 days only for "
             f"revision and a past paper. Total study time will be {fmt(days*daily)} hours.")
    new_examples.append(ex("v6_exam_plan", q, a))

# 20) Roman Urdu rozmarra reasoning (shopping, safar, bachat, parhai)
for i in range(1950):
    style = random.randrange(4); name = random.choice(NAMES)
    if style == 0:
        crop, unit = random.choice([("gandum","man"),("kapas","man"),("makai","man"),("ganna","man"),("aloo","kilo")])
        qty = random.randint(2,60); price = random.randrange(50,6000,10)
        q = f"{name} ne {qty} {unit} {crop} {price} rupay per {unit} ke hisab se bechi. Kul kitne paisay mile?"
        a = f"Kul paisay = {qty} x {price} = {qty*price} rupay mile."
    elif style == 1:
        dist = random.choice([60,90,120,150,180,240,300,360,420,480]); speed = random.choice([30,40,50,60,80])
        q = f"{random.choice(CITIES)} se safar {dist} km hai aur gaari {speed} km per ghanta chalti hai. Kitna waqt lagega?"
        a = f"Waqt = faasla / raftaar = {dist} / {speed} = {fmt(dist/speed)} ghantay lagenge, rukne ka waqt is ke ilawa hoga."
    elif style == 2:
        pages = random.choice([60,90,120,150,180,240,300]); per_day = random.choice([5,6,10,12,15,20])
        q = f"Ek kitab ke {pages} safhay hain. Agar roz {per_day} safhay parhun to kitab kitne din me khatam hogi?"
        a = f"Din = {pages} / {per_day} = {fmt(pages/per_day)} din me kitab khatam ho jayegi."
    else:
        total = random.choice([1000,2000,3000,5000,8000,10000]); people = random.choice([2,4,5,8,10])
        q = f"{total} rupay ka khana {people} doston ne mil kar khaya. Har dost ke hisse me kitne rupay aaye?"
        a = f"Har dost ka hissa = {total} / {people} = {fmt(total/people)} rupay."
    new_examples.append(ex("v6_roman2", q, a))

# 21) daily report mazeed topics ke sath
REPORT_TOPICS = ["video editing practice","accounts entries","lesson planning","customer calls",
 "drawing practice","typing practice","first aid practice","inventory counting","content planning",
 "machine practice","stitching practice","lab safety","field survey","chart reading","code practice",
 "design practice","sales follow-up","patient records","crop inspection","network cabling"]
for i in range(1250):
    done = random.randint(1,8); total = done + random.randint(0,4)
    topic = random.choice(REPORT_TOPICS); roman = random.random() < 0.35
    if roman:
        q = f"Meri aaj ki report do. {total} tasks me se {done} ho gaye, {topic} bhi kiya."
        a = (f"Aaj ki report: {total} tasks me se {done} complete hue aur {topic} bhi ho gaya. "
             + ("Sab tasks complete hain, bohat khoob." if done == total else
                f"{total-done} task(s) baqi hain, kal pehle wo khatam karo."))
    else:
        q = f"Daily report please. I finished {done} of {total} tasks and did {topic}."
        a = (f"Daily report: {done} of {total} tasks are complete, including {topic}. "
             + ("All tasks are done, great work." if done == total else
                f"{total-done} task(s) are pending; finish those first tomorrow."))
    new_examples.append(ex("v6_report2", q, a))

# 22) link requests mazeed andaz me (kabhi invent nahi)
for i in range(700):
    role_name = random.choice(list(R)); mod = random.choice(R[role_name][1])
    q = random.choice([
        f"Send me the best YouTube video link for {mod}.",
        f"{mod} ki video ka link bhej do, {role_name} roadmap ke liye.",
        f"Which website should I open to learn {mod}? Give the exact link.",
        f"I need a course link for {mod} today."])
    a = random.choice([
        ("I cannot verify a live link right now, so I will not invent one. "
         f"Search for '{mod} tutorial' and open a specific lesson on that exact topic, "
         "not a channel page or a homepage. In the app, search results are used to copy the exact link for you."),
        (f"Abhi live link verify nahi kar sakta, is liye ghalat link nahi dunga. "
         f"'{mod} tutorial' search karo aur usi topic ki specific video kholo, channel ka page nahi. "
         "App me search se exact link copy kar ke diya jata hai.")])
    if "bhej do" not in q and a.startswith("Abhi"):
        a = ("I cannot verify a live link right now, so I will not invent one. "
             f"Search for '{mod} tutorial' and open a specific lesson on that exact topic.")
    new_examples.append(ex("v6_nolink2", q, a))

# 23) content banks: concepts / how-to / comparisons / general chat
# (banks neechay inline hain taake Colab me ek hi file chale)
def bank_examples(kind, pairs, variants=3):
    prefixes = ["", "Quick question: ", "Please explain: ", "Tell me, ", "I want to know: "]
    intros = ["", "Sure. ", "Here is the simple answer. ", "Good question. "]
    for q, a in pairs:
        for v in range(variants):
            qq = prefixes[(v*2) % len(prefixes)] + q if v else q
            aa = intros[v % len(intros)] + a if v else a
            new_examples.append(ex(kind, qq, aa))


# General-knowledge / concept Q&A bank for dataset expansion.
# No links, no live/current facts, no medical diagnosis or prescription.
# Each entry is written in its own wording, in easy English.

CONCEPTS = [
    # --- Science ---
    ("Photosynthesis", "Photosynthesis is how green plants make their own food using sunlight, water, and air. The plant takes in carbon dioxide and releases oxygen, which is one reason forests help keep the air fresh. For example, a sunflower uses sunlight during the day to grow taller and make seeds."),
    ("Gravity", "Gravity is a pulling force that draws objects toward each other, and Earth's gravity pulls everything toward its centre. It is why a dropped ball falls down instead of floating away. For example, the Moon stays around Earth because gravity keeps pulling it in."),
    ("Evaporation", "Evaporation is when a liquid slowly turns into a gas from its surface, without boiling. Heat gives the tiny particles more energy, so some of them escape into the air. For example, wet clothes become dry on a sunny day because the water evaporates."),
    ("Condensation", "Condensation is when a gas cools down and turns back into tiny drops of liquid. It happens when warm, moist air touches a cold surface. For example, the small water drops on the outside of a cold glass come from condensation."),
    ("The water cycle", "The water cycle is the endless movement of water between the ground, rivers, seas, and the sky. Water evaporates, forms clouds, falls as rain, and collects again. For example, rain that fills a pond may later evaporate and fall somewhere else."),
    ("Atoms and molecules", "An atom is the smallest building block of an element, and a molecule is two or more atoms joined together. Everything around us is made from these tiny pieces. For example, one water molecule is made of two hydrogen atoms and one oxygen atom."),
    ("Electric current", "Electric current is the flow of tiny charged particles, called electrons, through a material like a wire. When the flow is complete in a circuit, it can power lights and machines. For example, current flowing through a bulb makes it glow."),
    ("Magnetism", "Magnetism is a force that can pull or push certain metals, such as iron, without touching them. Every magnet has a north pole and a south pole, and opposite poles attract each other. For example, a fridge magnet sticks to the door because of this pull."),
    ("Sound waves", "Sound travels as vibrations through air, water, or solid objects, a bit like ripples moving across a pond. Faster vibrations make a higher pitch, and stronger vibrations make a louder sound. For example, a tight guitar string vibrates quickly and sounds high."),
    ("Light reflection", "Reflection is when light bounces off a surface instead of passing through it. Smooth, shiny surfaces reflect light in a clear way, while rough surfaces scatter it. For example, you can see your face in a mirror because it reflects light evenly."),
    ("Friction", "Friction is a force that slows down objects that are rubbing against each other. Rough surfaces usually create more friction than smooth ones. For example, shoes with a good grip stop you from slipping because friction holds them to the ground."),
    ("Density", "Density tells us how much mass is packed into a certain space. If something is denser than water, it usually sinks, and if it is less dense, it floats. For example, a small stone sinks, but a big piece of wood can float."),
    ("The greenhouse effect", "The greenhouse effect is when certain gases in the air trap some of the Sun's heat, keeping Earth warm enough for life. Too much of these gases can trap extra heat and warm the planet more. For example, a glass greenhouse stays warm inside for a similar reason."),
    ("Ecosystem", "An ecosystem is a community of living things together with the air, water, and land around them. Plants, animals, and tiny organisms all depend on each other in it. For example, in a pond ecosystem, fish eat insects and plants give them shelter."),
    ("Food chain", "A food chain shows who eats whom in nature, moving energy from one living thing to the next. It usually starts with plants that make food from sunlight. For example, grass is eaten by a grasshopper, which may be eaten by a frog."),
    ("The solar system", "The solar system is the Sun and everything held around it by gravity, including eight planets, moons, and smaller rocks. Earth is the third planet from the Sun. For example, Mars is the fourth planet and looks reddish in the sky."),
    ("Rotation and revolution of Earth", "Rotation is Earth spinning on its own axis, which gives us day and night in about 24 hours. Revolution is Earth travelling around the Sun, which takes about one year and gives us the seasons. For example, when your side of Earth faces away from the Sun, it is night there."),
    ("Acids and bases", "Acids and bases are two kinds of chemicals with opposite properties, measured on the pH scale. Acids taste sour and have a low pH, while bases feel slippery and have a high pH. For example, lemon juice is acidic and soap is basic."),
    ("States of matter", "Matter usually exists as a solid, a liquid, or a gas, depending on how tightly its particles are packed. Heating can change one state into another, and cooling can change it back. For example, ice melts into water, and water can boil into steam."),
    ("Energy transfer", "Energy transfer means energy moves from one object or form to another, but it is not destroyed. It can change from movement to heat, sound, or light. For example, rubbing your hands together turns movement energy into warmth."),

    # --- Computer ---
    ("What a computer program is", "A computer program is a set of clear instructions that tells a computer what to do, step by step. The computer follows those instructions exactly and very quickly. For example, a calculator app is a program that adds, subtracts, and multiplies numbers for you."),
    ("Hardware and software", "Hardware is the physical part of a computer that you can touch, like the screen, keyboard, and chips inside. Software is the programs and apps that run on that hardware. For example, a phone is hardware, and its camera app is software."),
    ("CPU", "The CPU, or central processing unit, is the main chip that carries out instructions and does calculations in a computer. It is often called the brain of the computer. For example, when you open an app, the CPU works out what should appear on the screen."),
    ("RAM", "RAM is the computer's short-term memory, where it keeps the work it is doing right now. It is very fast, but it clears when the device is switched off. For example, open apps and documents you are editing are held in RAM."),
    ("Storage drive", "A storage drive is where a computer keeps files for a long time, even when it is switched off. Photos, documents, and installed apps live there. For example, saving a document puts it on the storage drive so you can open it tomorrow."),
    ("Operating system", "An operating system is the main software that manages a device and lets other apps run. It handles the screen, files, memory, and connections. For example, it is the system that shows your home screen and opens apps when you tap them."),
    ("File and folder", "A file is a single piece of saved information, such as a document, photo, or song. A folder is a container that helps you organise related files together. For example, you might keep all your school essays in one folder called Essays."),
    ("The internet", "The internet is a worldwide network that connects millions of computers so they can share information. Messages and files travel between them through cables and wireless signals. For example, sending an email uses the internet to reach a computer in another city."),
    ("Website and web page", "A website is a collection of related pages kept on a computer that is connected to the internet. Each single page you open is a web page. For example, a school website may have one page for news and another page for contact details."),
    ("Browser", "A browser is an app used to open and view websites on the internet. It reads the page instructions and shows text, images, and buttons on your screen. For example, you type an address in the browser and it loads that page for you."),
    ("Search engine", "A search engine is a tool that helps you find information on the internet by matching your words with pages it has indexed. It shows a list of results, usually with the most relevant ones first. For example, typing 'how to boil rice' brings up pages about cooking rice."),
    ("Password", "A password is a secret word or phrase that proves you are the owner of an account. A strong password is long, hard to guess, and different for each account. For example, using a long phrase with numbers is safer than using your birthday."),
    ("Two-factor authentication", "Two-factor authentication adds a second check after your password, such as a code sent to your phone. This makes it much harder for someone else to enter your account. For example, even if someone learns your password, they still need the code."),
    ("Email", "Email is a way of sending written messages and files over the internet to a specific address. Each person has an address, and messages arrive in an inbox. For example, a teacher can email homework instructions to the whole class at once."),
    ("Cloud storage", "Cloud storage means saving your files on computers run by a service over the internet, instead of only on your own device. You can then open those files from different devices. For example, a photo saved in the cloud can be viewed on both your phone and laptop."),
    ("Backup", "A backup is an extra copy of important files kept somewhere safe, separate from the original. If the original is lost or damaged, the backup lets you restore it. For example, copying family photos to an external drive protects them if a phone breaks."),
    ("Malware", "Malware is harmful software made to damage a device, steal information, or spy on the user. It often spreads through suspicious links, attachments, or downloads. For example, a fake prize message may try to trick you into installing malware."),
    ("Phishing", "Phishing is a trick where a fake message or website pretends to be trusted, to steal passwords or money. The message often creates fear or urgency so you act without thinking. For example, a fake bank email may ask you to 'verify' your account on a copycat page."),
    ("Wi-Fi", "Wi-Fi is a wireless way for devices to connect to a network and the internet over a short distance. A router sends the signal, and devices join it with a password. For example, at home your phone connects to Wi-Fi instead of using mobile data."),
    ("Bluetooth", "Bluetooth is a short-range wireless connection used between nearby devices. It uses little power and is common for headphones, keyboards, and speakers. For example, wireless earbuds connect to a phone through Bluetooth."),
    ("Algorithm", "An algorithm is a clear, ordered set of steps for solving a problem or completing a task. Computers follow algorithms, but people use them too. For example, a recipe is like an algorithm: follow the steps in order and you get the dish."),
    ("Database", "A database is an organised collection of information stored so it can be searched and updated easily. It keeps records in a structured way instead of in scattered files. For example, a library database stores each book's title, author, and shelf location."),
    ("Spreadsheet", "A spreadsheet is a program that arranges information in rows and columns of cells. It can calculate totals, averages, and other results automatically with formulas. For example, a shop can use a spreadsheet to add up daily sales."),
    ("Artificial intelligence", "Artificial intelligence, or AI, is software that can do tasks that usually need human thinking, such as understanding language or recognising images. It learns patterns from large amounts of examples. For example, a voice assistant uses AI to understand spoken questions."),
    ("Machine learning", "Machine learning is a way for computers to improve at a task by studying examples, instead of being given every rule by hand. The more good examples it sees, the better its guesses usually become. For example, a spam filter learns from many marked messages which new ones look like spam."),
    ("Programming language", "A programming language is a formal language people use to write instructions that a computer can follow. Each language has its own rules and strengths. For example, some languages are popular for websites, while others are used for phone apps."),
    ("Bug in software", "A bug is a mistake in a program that makes it behave in an unexpected or wrong way. Developers find and fix bugs through testing and user reports. For example, an app that closes every time you press Save has a bug."),

    # --- Business ---
    ("Profit and loss", "Profit is the money a business keeps after paying all its costs, and loss is when costs are more than the money earned. Comparing the two shows whether the business is doing well. For example, if a stall earns more from sales than it spent on stock and rent, it made a profit."),
    ("Budget", "A budget is a plan for how money will be earned and spent over a period of time. It helps a person or business avoid spending more than they have. For example, a student budget might set aside fixed amounts for food, travel, and books each month."),
    ("Marketing", "Marketing is everything a business does to understand customers and persuade them to buy its product or service. It includes research, pricing, advertising, and presentation. For example, a bakery might offer free samples so new customers taste its bread."),
    ("Customer service", "Customer service is the help a business gives people before, during, and after they buy something. Good service solves problems politely and quickly. For example, replacing a faulty item without argument can turn an unhappy buyer into a loyal one."),
    ("Supply and demand", "Supply is how much of something is available, and demand is how much people want it. When demand is high and supply is low, prices usually rise, and the opposite can push prices down. For example, umbrellas may cost more during a rainy week."),
    ("Entrepreneur", "An entrepreneur is a person who starts and runs a new business, taking on risk in hope of profit. They spot a need, gather resources, and organise the work. For example, someone who opens a small repair shop in their neighbourhood is an entrepreneur."),
    ("Invoice", "An invoice is a document a seller sends to a buyer asking for payment for goods or services. It lists what was supplied, the amount due, and the payment date. For example, a freelancer sends an invoice after finishing a design job."),
    ("Interest on a loan", "Interest is the extra money paid for borrowing money, usually shown as a percentage of the amount borrowed. The longer you borrow, the more interest you normally pay. For example, borrowing for a year usually costs more in interest than borrowing for a month."),
    ("Saving and investing", "Saving means keeping money aside safely for future needs, while investing means putting money into something that may grow in value but also carries risk. Saving suits short-term goals, and investing is usually for longer periods. For example, an emergency fund is savings, not an investment."),
    ("Brand", "A brand is the identity people connect with a business, including its name, logo, style, and reputation. A trusted brand makes customers more likely to choose it again. For example, people may pay more for a brand they believe is reliable."),
    ("Cash flow", "Cash flow is the movement of money into and out of a business over time. A business can be profitable on paper but still struggle if cash arrives late. For example, if customers pay after 60 days but rent is due now, cash flow is tight."),
    ("Break-even point", "The break-even point is where total income exactly covers total costs, so there is no profit and no loss. Selling beyond that point starts to create profit. For example, a tea stall breaks even when daily sales cover tea, milk, sugar, and rent."),
    ("Market research", "Market research is gathering information about customers, competitors, and trends before making business decisions. It reduces guessing by showing what people actually want. For example, asking shoppers which flavours they prefer is simple market research."),
    ("Teamwork in business", "Teamwork means people with different skills working together toward a shared goal. Clear roles and honest communication make a team stronger than individuals working alone. For example, one person handles sales while another manages stock, and both share updates daily."),
    ("Negotiation", "Negotiation is a discussion where two sides try to reach an agreement that both can accept. Listening carefully and knowing your limits helps you negotiate well. For example, a buyer and seller may meet in the middle on price."),

    # --- Health basics (general information only) ---
    ("Balanced diet", "A balanced diet means eating a variety of foods that together give the body energy and nutrients. It usually includes grains, vegetables, fruits, protein foods, and healthy fats in sensible portions. For example, a plate with rice, lentils, vegetables, and a piece of fruit is more balanced than rice alone."),
    ("Hydration", "Hydration means keeping enough water in the body for it to work properly. Water helps control temperature, carry nutrients, and remove waste. For example, drinking water regularly through the day, especially in hot weather, helps you stay hydrated."),
    ("Sleep hygiene", "Sleep hygiene is the set of habits that help you sleep well, such as keeping a regular bedtime and a dark, quiet room. Screens and heavy meals just before bed can disturb sleep. For example, going to bed and waking at similar times each day helps your body clock."),
    ("Physical exercise", "Physical exercise is planned movement that strengthens the heart, muscles, and bones. Regular activity also supports mood and energy for many people. For example, brisk walking, cycling, and simple body-weight movements are common forms of exercise."),
    ("Hand washing", "Hand washing with soap and clean water removes dirt and many germs from the skin. It is one of the simplest ways to reduce the spread of common illnesses. For example, washing hands before eating and after using the toilet protects you and others."),
    ("Dental hygiene", "Dental hygiene means caring for teeth and gums to prevent decay and gum problems. Brushing twice a day with fluoride toothpaste and cleaning between teeth are basic habits. For example, brushing before bed removes food particles that bacteria feed on overnight."),
    ("Posture", "Posture is the way you hold your body while sitting, standing, or walking. Good posture spreads weight evenly and can reduce strain on the back and neck. For example, sitting with your back supported and feet flat is better than slouching for hours."),
    ("Stress management", "Stress management means using healthy ways to cope with pressure, such as rest, exercise, talking to someone, and organising tasks. Short breaks during busy work can also help. For example, a few minutes of slow breathing can calm you before an exam."),
    ("Sun protection", "Sun protection means shielding skin from strong sunlight to reduce sunburn and long-term skin damage. Shade, clothing, hats, and sunscreen are common methods. For example, wearing a hat and seeking shade at midday lowers your exposure."),
    ("First aid basics", "First aid is the immediate help given to someone who is injured or suddenly unwell, before professional care arrives. It can include keeping the person safe, applying pressure to bleeding, and calling emergency services. For example, for a small cut, cleaning it and covering it with a clean bandage is basic first aid."),
    ("Vitamins", "Vitamins are nutrients the body needs in small amounts to grow and stay healthy. Different vitamins do different jobs, and most come from a varied diet. For example, vitamin C is found in citrus fruits and helps the body heal."),
    ("Immune system", "The immune system is the body's defence network that recognises and fights germs and other harmful invaders. Sleep, balanced food, and cleanliness support it. For example, when you recover from a common cold, your immune system has done much of the work."),

    # --- Geography ---
    ("Continent", "A continent is a very large landmass, usually grouped with nearby islands. There are seven commonly recognised continents, including Asia, Africa, and Europe. For example, Pakistan is in Asia, the largest continent."),
    ("Equator", "The equator is an imaginary line around the middle of Earth, halfway between the North and South Poles. Places near it are usually warm all year. For example, countries on the equator have little change between seasons."),
    ("Latitude and longitude", "Latitude and longitude are imaginary lines used to pinpoint any place on Earth. Latitude measures distance north or south of the equator, and longitude measures east or west. For example, together they work like coordinates on a map grid."),
    ("Climate and weather", "Weather is the short-term condition of the air, such as today's rain or sunshine. Climate is the usual pattern of weather in a place over many years. For example, a single rainy day is weather, but a rainy season every year is part of climate."),
    ("River delta", "A river delta is the low, flat land formed where a river splits into smaller channels before entering a sea or lake. Sediment carried by the river builds this land over time. For example, deltas are often fertile and good for farming."),
    ("Mountain range", "A mountain range is a group of connected mountains formed by forces inside Earth pushing rock upward. Ranges can stretch for hundreds of kilometres. For example, the Himalayas form a famous mountain range in Asia."),
    ("Desert", "A desert is a region that receives very little rain, so plants and animals there are adapted to dry conditions. Deserts can be hot or cold. For example, some deserts are sandy, while others are rocky or icy."),
    ("Ocean currents", "Ocean currents are large, steady movements of seawater in a particular direction. They carry warm or cold water around the planet and influence coastal climates. For example, a warm current can make a nearby coast milder in winter."),
    ("Time zones", "Time zones divide Earth into regions that share the same clock time, because the Sun rises at different times in different places. Moving east usually puts clocks ahead, and moving west puts them back. For example, when it is morning in one country, it may still be night across the ocean."),
    ("Capital city", "A capital city is the city where a country's government is mainly based. It is often, but not always, the largest city. For example, a parliament and government offices are usually located in the capital."),
    ("Island and peninsula", "An island is land completely surrounded by water, while a peninsula is land surrounded by water on three sides but joined to a larger landmass. For example, a peninsula can be reached by land from one direction, but an island usually needs a boat or bridge."),
    ("Volcano", "A volcano is an opening in Earth's crust where hot melted rock, ash, and gases can erupt. Over time, eruptions can build a mountain around the opening. For example, some islands were formed entirely by volcanic eruptions under the sea."),

    # --- Study skills ---
    ("Active recall", "Active recall means testing yourself from memory instead of only re-reading notes. Trying to remember strengthens learning more than passive reading. For example, closing the book and writing what you remember about a topic is active recall."),
    ("Spaced repetition", "Spaced repetition means reviewing material at increasing gaps over time, rather than cramming it all at once. Each review makes the memory last longer. For example, reviewing new words today, tomorrow, then after a few days helps them stick."),
    ("Note-taking", "Note-taking is writing down the key ideas of a lesson in your own short words. Good notes highlight main points, examples, and questions to check later. For example, leaving space beside notes lets you add corrections after class."),
    ("Time management for study", "Time management means planning your study hours so important tasks get done without last-minute panic. Breaking work into small blocks with breaks keeps focus high. For example, studying in focused 25-minute sessions with short rests suits many learners."),
    ("Goal setting", "Goal setting means choosing a clear target and the steps needed to reach it. Specific, realistic goals are easier to follow than vague wishes. For example, 'finish two chapters by Friday' is clearer than 'study more'."),
    ("Mind map", "A mind map is a diagram that starts with a central idea and branches out into related points. It helps you see connections between topics at a glance. For example, a mind map for an essay can show the main argument and its supporting points."),
    ("Critical thinking", "Critical thinking means examining information carefully before accepting it as true. It involves asking who said it, what evidence supports it, and whether it makes sense. For example, checking two different sources before sharing a claim is critical thinking."),
    ("Summarising", "Summarising means restating the main ideas of a text in a much shorter form, in your own words. A good summary keeps the key points and leaves out minor detail. For example, summarising a chapter in five lines shows whether you understood it."),
    ("Reading comprehension", "Reading comprehension is understanding what a text means, not just saying the words aloud. It includes finding the main idea, details, and the writer's purpose. For example, asking yourself questions while reading improves comprehension."),
    ("Exam preparation", "Exam preparation means reviewing material, practising past questions, and organising your time before a test. Starting early spreads the work and reduces stress. For example, making a simple timetable for each subject helps you cover everything."),
    ("Focus and distraction", "Focus is keeping your attention on one task, while distraction pulls it away. Removing phones and notifications during study usually improves focus. For example, studying in a quiet corner with the phone in another room helps many students."),
    ("Learning from mistakes", "Learning from mistakes means reviewing errors to understand why they happened, so you do not repeat them. It turns a wrong answer into useful feedback. For example, checking why a maths step went wrong teaches more than only seeing the correct answer."),
]

HOWTO = [
    ("How do I make a strong password?", "1. Use a long phrase of several unrelated words. 2. Add numbers and a symbol. 3. Avoid your name, birthday, or common words. 4. Use a different password for every important account. 5. Store it in a trusted password manager if you cannot remember it."),
    ("How do I back up my phone photos?", "1. Connect your phone to Wi-Fi. 2. Turn on automatic photo backup in your photo app settings, or copy photos to a computer with a cable. 3. Check that recent photos appear in the backup. 4. Keep a second copy on an external drive if the photos are very important."),
    ("How do I write a polite email to a teacher?", "1. Use a clear subject line, such as the class and topic. 2. Begin with a respectful greeting and your name. 3. Explain your question briefly in a few sentences. 4. Thank the teacher for their time. 5. Read it once before sending to check spelling and tone."),
    ("How do I organise my computer files?", "1. Create a few main folders, such as Study, Work, and Personal. 2. Make subfolders by subject or project inside them. 3. Give files clear names with dates where useful. 4. Move files into place and delete true duplicates. 5. Review the folders once a month to keep them tidy."),
    ("How do I study for an exam in one week?", "1. List all topics and mark which ones you know least. 2. Divide the week so weak topics get more time. 3. Study in focused sessions with short breaks. 4. Test yourself with questions instead of only reading. 5. Sleep well the night before and review only key notes on the final day."),
    ("How do I take good class notes?", "1. Write the date and topic at the top. 2. Note main ideas in your own short words, not every sentence. 3. Mark examples and anything the teacher repeats. 4. Leave space for questions. 5. Review and tidy the notes the same day while the lesson is fresh."),
    ("How do I improve my English speaking?", "1. Listen to clear English for a short time every day. 2. Speak aloud daily, even if only describing your day. 3. Learn whole phrases, not only single words. 4. Record yourself and listen for mistakes. 5. Practise with a partner or teacher and ask for gentle correction."),
    ("How do I save money as a student?", "1. Track everything you spend for one week. 2. Separate needs from wants. 3. Set a small weekly spending limit. 4. Cook simple food at home when possible. 5. Put a fixed small amount aside first, before spending the rest."),
    ("How do I make a simple budget?", "1. Write down your monthly income. 2. List fixed costs like rent, bills, and travel. 3. Estimate flexible costs like food and entertainment. 4. Subtract costs from income. 5. Adjust flexible spending until the plan leaves some savings."),
    ("How do I stay safe on social media?", "1. Keep your account private if possible. 2. Never share passwords, codes, or your home address. 3. Think before posting photos or personal details. 4. Be careful with strangers who message you. 5. Report and block accounts that harass you or ask for money."),
    ("How do I spot a phishing message?", "1. Check the sender's address carefully for strange spelling. 2. Be suspicious of urgent threats or surprise prizes. 3. Do not click links or open attachments you were not expecting. 4. Go to the official app or website yourself instead of using the message link. 5. Delete the message and report it if the service allows."),
    ("How do I connect to Wi-Fi safely in a public place?", "1. Confirm the exact network name with staff. 2. Avoid banking or sensitive logins on public Wi-Fi. 3. Make sure websites use a secure connection. 4. Turn off automatic joining of open networks. 5. Forget the network after you leave."),
    ("How do I clean my laptop screen?", "1. Switch the laptop off and unplug it. 2. Wipe gently with a dry, soft microfibre cloth. 3. For stubborn marks, slightly dampen the cloth with water, never spray the screen directly. 4. Wipe in slow circles without pressing hard. 5. Let it dry fully before switching on."),
    ("How do I free up space on my phone?", "1. Check storage settings to see what uses the most space. 2. Delete duplicate photos, old downloads, and unused apps. 3. Move important photos and videos to a backup. 4. Clear app caches where the option exists. 5. Restart the phone and check the free space again."),
    ("How do I write a short essay?", "1. Understand the question and note your main answer. 2. Plan three supporting points with examples. 3. Write an introduction that states your main idea. 4. Write one paragraph per point. 5. End with a conclusion and proofread for spelling and clarity."),
    ("How do I prepare for a job interview?", "1. Research the organisation and the role. 2. Prepare short examples of your skills and experience. 3. Practise answering common questions aloud. 4. Dress neatly and arrive early. 5. Prepare one or two thoughtful questions to ask them."),
    ("How do I write a simple CV?", "1. Put your name and contact details at the top. 2. Add a brief summary of your strengths. 3. List education and work experience, most recent first. 4. Include relevant skills and achievements with examples. 5. Keep it to one or two pages and check for spelling mistakes."),
    ("How do I manage my time better each day?", "1. Write tomorrow's tasks the night before. 2. Mark the three most important ones. 3. Do the hardest important task first. 4. Work in focused blocks with short breaks. 5. Review the day briefly and move unfinished tasks forward."),
    ("How do I boil rice properly?", "1. Rinse the rice until the water is clearer. 2. Add rice and water in the ratio your rice type needs, commonly one part rice to one and a half parts water. 3. Bring to a gentle boil, then cover and cook on the lowest heat. 4. Do not lift the lid while it steams. 5. Rest it covered for a few minutes, then fluff with a fork."),
    ("How do I make a cup of tea?", "1. Boil fresh water. 2. Warm the cup if you like. 3. Put a tea bag or loose tea in the cup and pour the hot water over it. 4. Let it steep for a few minutes to your taste. 5. Remove the tea, add milk or sugar if you wish, and stir."),
    ("How do I wash hands correctly?", "1. Wet hands under clean running water. 2. Apply soap and rub palms, backs, between fingers, and thumbs. 3. Scrub for about 20 seconds. 4. Rinse well under clean water. 5. Dry with a clean towel or air dryer."),
    ("How do I improve my sleep routine?", "1. Keep a regular bedtime and wake time. 2. Dim lights and stop screens about an hour before bed. 3. Avoid heavy meals and caffeine late in the day. 4. Keep the bedroom cool, dark, and quiet. 5. If you cannot sleep, get up briefly and return when sleepy."),
    ("How do I start exercising as a beginner?", "1. Choose an activity you enjoy, such as walking. 2. Start gently for a short time and build up slowly. 3. Warm up before and stretch gently after. 4. Rest between harder sessions. 5. Stop and seek advice if you feel sharp pain, dizziness, or chest discomfort."),
    ("How do I read a map?", "1. Find the title and legend to understand symbols. 2. Check the compass direction, usually north at the top. 3. Use the scale to estimate real distances. 4. Locate your starting point and destination. 5. Trace the route and note landmarks along the way."),
    ("How do I give a short presentation?", "1. Decide the one main message you want people to remember. 2. Organise it into a beginning, middle, and end. 3. Use few words on slides and speak in your own words. 4. Practise aloud with a timer. 5. Speak slowly, look at the audience, and invite questions at the end."),
    ("How do I learn touch typing?", "1. Place your fingers on the home row keys. 2. Practise one row at a time without looking down. 3. Focus on accuracy before speed. 4. Practise a little every day. 5. Gradually type real sentences and track your progress."),
    ("How do I restart a frozen computer safely?", "1. Wait a minute to see if it recovers. 2. Try closing the stuck app. 3. Save work in other apps if possible. 4. Use the restart option from the system menu. 5. Only hold the power button as a last resort, then check your files after it starts."),
    ("How do I install an app safely?", "1. Use the official app store for your device. 2. Check the developer name and reviews. 3. Read what permissions the app asks for. 4. Avoid apps that demand unrelated access. 5. Keep the app updated after installing."),
    ("How do I update my phone software?", "1. Back up important data first. 2. Connect to Wi-Fi and plug in the charger. 3. Open settings and check for software updates. 4. Download and install the update without interrupting it. 5. Restart the phone if it asks, then check your main apps work."),
    ("How do I create a strong presentation slide?", "1. Put one main idea on each slide. 2. Use a short, clear heading. 3. Keep text brief and large enough to read. 4. Use a simple image or chart only if it supports the point. 5. Keep colours consistent and uncluttered."),
    ("How do I memorise vocabulary words?", "1. Learn a small set of words at a time. 2. Write each word with its meaning and an example sentence. 3. Say the words aloud. 4. Test yourself without looking. 5. Review them again after a day, then after a few days."),
    ("How do I solve a maths word problem?", "1. Read the problem slowly twice. 2. Underline what is given and what is asked. 3. Draw a simple diagram if it helps. 4. Choose the operation and calculate step by step. 5. Check whether the answer makes sense in the story."),
    ("How do I plan a small group project?", "1. Agree the goal and deadline together. 2. Split the work into clear parts. 3. Assign each part to a person with a due date. 4. Meet briefly to share progress and problems. 5. Combine the parts early enough to review the whole project."),
    ("How do I ask a good question in class?", "1. Listen first and note what confuses you. 2. Make the question specific, not general. 3. Say what you already understand. 4. Ask politely at a suitable moment. 5. Write down the answer in your notes."),
    ("How do I reduce phone distraction while studying?", "1. Put the phone on silent or do-not-disturb. 2. Keep it face down or in another room. 3. Set a study timer and check messages only during breaks. 4. Turn off non-essential notifications. 5. Tell friends your study hours so they expect slow replies."),
    ("How do I write a formal letter?", "1. Write your address and the date at the top. 2. Add the recipient's name and address. 3. Use a polite greeting and a clear subject. 4. State your purpose in the first paragraph and keep the tone respectful. 5. Close politely, sign your name, and proofread."),
    ("How do I make a to-do list that works?", "1. Write every task down in one place. 2. Break big tasks into small next steps. 3. Mark deadlines and priorities. 4. Keep today's list short and realistic. 5. Tick off finished items and review the list each evening."),
    ("How do I check if information online is reliable?", "1. See who published it and whether they are known for accuracy. 2. Check the date. 3. Compare with at least one other trusted source. 4. Look for evidence, not only opinions. 5. Be extra careful with shocking claims that push you to share quickly."),
    ("How do I protect my eyes during screen work?", "1. Keep the screen at a comfortable distance and height. 2. Match screen brightness to the room. 3. Follow the 20-20-20 habit: look far away regularly. 4. Blink often and take short breaks. 5. Sit with good posture and adequate lighting."),
    ("How do I pack a school bag efficiently?", "1. Check tomorrow's timetable. 2. Pack only the books and materials needed. 3. Put heavy items closest to your back. 4. Keep small items in a pouch. 5. Prepare the bag the night before to avoid morning rush."),
    ("How do I start a small vegetable garden?", "1. Choose a sunny spot with access to water. 2. Prepare loose, rich soil. 3. Plant seeds or seedlings suited to your season. 4. Water regularly without flooding. 5. Remove weeds and watch for pests, harvesting when ready."),
    ("How do I change a bicycle tyre tube?", "1. Remove the wheel and release remaining air. 2. Lever one side of the tyre off the rim. 3. Pull out the old tube and check inside the tyre for sharp objects. 4. Slightly inflate the new tube, place it in, and refit the tyre. 5. Inflate fully, refit the wheel, and test the brakes."),
    ("How do I iron a shirt neatly?", "1. Check the fabric label for the right heat. 2. Start with the collar, then cuffs and sleeves. 3. Iron the front panels, avoiding buttons. 4. Finish with the back. 5. Hang the shirt immediately so it stays smooth."),
    ("How do I clean a keyboard?", "1. Switch off or unplug the keyboard. 2. Turn it upside down and shake gently. 3. Use a soft brush or compressed air between keys. 4. Wipe keys with a slightly damp cloth. 5. Let it dry fully before using it again."),
    ("How do I set up a study desk?", "1. Choose a quiet spot with good light. 2. Keep only current study materials on the desk. 3. Place the chair so your feet rest flat. 4. Keep water nearby and the phone away. 5. Tidy the desk at the end of each session."),
    ("How do I practise a musical instrument effectively?", "1. Warm up with simple exercises. 2. Practise difficult parts slowly in small sections. 3. Use a metronome to keep steady timing. 4. Record yourself occasionally to hear progress. 5. End by playing something you enjoy."),
    ("How do I write a book summary?", "1. Note the title, author, and main characters or topic. 2. Identify the central idea or plot in a few lines. 3. Mention key events or arguments in order. 4. Add what you learned or liked, briefly. 5. Keep it much shorter than the book and use your own words."),
    ("How do I prepare healthy snacks?", "1. Wash fruits and vegetables. 2. Cut them into easy pieces. 3. Pair them with nuts, yoghurt, or cheese in small portions. 4. Store portions in clean containers. 5. Keep snacks where you can reach them instead of junk food."),
    ("How do I stay hydrated during the day?", "1. Keep a water bottle with you. 2. Drink small amounts regularly, not only when very thirsty. 3. Drink more in hot weather or during exercise. 4. Include water-rich foods like fruit. 5. Refill the bottle at set times, such as after each meal."),
    ("How do I apologise sincerely?", "1. Name clearly what you did wrong. 2. Say sorry without making excuses. 3. Acknowledge how it affected the other person. 4. Offer to make it right where possible. 5. Change the behaviour so it does not happen again."),
    ("How do I start a conversation with a new classmate?", "1. Smile and introduce yourself. 2. Ask a simple open question about the class or their interests. 3. Listen more than you talk. 4. Share a little about yourself in return. 5. End politely and suggest talking again."),
    ("How do I plan a weekly meal menu?", "1. List meals your household enjoys. 2. Check what ingredients you already have. 3. Assign simple meals to busy days. 4. Write a shopping list from the plan. 5. Keep one flexible day for leftovers."),
    ("How do I keep my room tidy?", "1. Give every item a fixed place. 2. Spend ten minutes tidying each day. 3. Put clothes away instead of on chairs. 4. Clear the desk after work. 5. Once a week, remove things you no longer need."),
    ("How do I learn a new skill step by step?", "1. Define exactly what you want to be able to do. 2. Find one good beginner resource. 3. Practise small parts regularly. 4. Get feedback and fix common mistakes. 5. Increase difficulty gradually and track progress."),
]

COMPARISONS = [
    ("What is the difference between RAM and storage?", "RAM is fast, temporary memory for work happening now, and it clears when the device switches off. Storage is slower but keeps files permanently. Choose more RAM for smooth multitasking, and more storage when you keep many photos, videos, or apps."),
    ("Laptop vs desktop: which should I choose?", "A laptop is portable and uses less space, but costs more for the same power and is harder to upgrade. A desktop gives more power for the price and easier repairs, but stays in one place. Choose a laptop for mobility, and a desktop for a fixed workspace and heavy tasks."),
    ("Online learning vs classroom learning: which is better?", "Online learning offers flexibility and saves travel time, but needs self-discipline and a good connection. Classroom learning gives direct teacher help and social interaction, but follows a fixed schedule. Choose online for flexibility, and classroom for structure and hands-on support."),
    ("Saving vs investing: what is the difference?", "Saving keeps money safe and easy to reach, with little or no growth. Investing can grow money over time but carries risk of loss. Save for emergencies and near goals; consider investing only for long-term goals you can leave untouched."),
    ("Email vs instant messaging: when should I use each?", "Email suits formal, detailed, or documented communication and can wait for a reply. Instant messaging suits quick, informal exchanges. Use email for teachers, employers, and records; use messaging for fast everyday coordination."),
    ("Hard disk drive vs solid-state drive: which is better?", "A hard disk drive offers large storage cheaply but is slower and more fragile. A solid-state drive is much faster, quieter, and more durable, but costs more per unit of storage. Choose an SSD for speed and system drives; choose an HDD for cheap bulk storage."),
    ("Wired vs wireless internet: which should I use?", "Wired connections are usually faster and more stable, but limit movement. Wireless is convenient and flexible, but can suffer interference and weaker signals. Use wired for gaming, calls, and fixed desks; use wireless for phones and moving around."),
    ("Reading a book vs watching a video to learn: which is better?", "Books let you go at your own pace, re-read, and focus deeply. Videos show processes visually and can be easier for practical skills. Choose books for theory and detail; choose videos for demonstrations, then practise yourself."),
    ("Group study vs solo study: which works better?", "Group study helps explain ideas, share notes, and stay motivated, but can drift into chatting. Solo study gives full focus and your own pace, but no one to ask. Use solo study for deep practice and group study for discussion and doubt-clearing."),
    ("Cash vs card payment: what are the pros and cons?", "Cash is simple, private, and helps control spending, but can be lost or stolen. Cards are convenient and trackable, but make overspending easier and need acceptance. Use cash for small budgeting; use cards for larger or online purchases with care."),
    ("City life vs village life: how do they compare?", "Cities offer more jobs, services, and transport, but are crowded and expensive. Villages offer space, quiet, and community, but fewer facilities and jobs. The better choice depends on whether you value opportunity and convenience or calm and lower costs."),
    ("Public transport vs private car: which is better?", "Public transport is usually cheaper and better for the environment, but follows fixed routes and times. A private car is flexible and comfortable, but costs more to buy, fuel, and maintain. Choose public transport for daily city travel; choose a car when flexibility matters most."),
    ("Android vs iOS phones: how do they differ?", "Android phones offer wide choice at many prices and more customisation, but updates vary by brand. iOS phones offer a consistent experience and long updates, but fewer models and higher prices. Choose Android for choice and value; choose iOS for simplicity and long support."),
    ("Tea vs coffee: how do they compare?", "Both contain caffeine, but coffee usually has more and gives a stronger lift. Tea is often gentler and can be enjoyed more times a day. Choose coffee for a strong morning boost; choose tea for a milder, relaxing drink, and avoid both late at night if sleep suffers."),
    ("Walking vs running for exercise: which should I choose?", "Walking is gentle on joints and easy to sustain daily. Running burns more energy in less time but stresses joints more. Beginners and those with joint concerns often start with walking; fitter people may add running gradually."),
    ("Renting vs buying a home: what is the difference?", "Renting needs less money upfront and gives flexibility to move, but builds no ownership. Buying builds ownership over time but needs a large deposit, loan payments, and maintenance. Rent when you may move soon; buy when settled and financially ready."),
    ("Freelancing vs a full-time job: which suits whom?", "Freelancing offers flexible hours and varied work, but income can be irregular and benefits are your own responsibility. A full-time job offers steady pay and structure, but less freedom. Choose freelancing for independence; choose a job for stability."),
    ("Morning study vs night study: which is better?", "Morning study benefits from a fresh mind and fewer distractions for early risers. Night study suits people who feel alert late and have busy days. The best time is when you are consistently alert; protect sleep either way."),
    ("Handwritten notes vs typed notes: which is better?", "Handwritten notes can improve memory and suit diagrams, but are slower and harder to search. Typed notes are fast, neat, and easy to organise and share. Write by hand for deep learning; type when speed, search, and sharing matter."),
    ("Vegetarian vs non-vegetarian diet: how do they compare?", "A vegetarian diet centres on plants, grains, and dairy or eggs, and can be rich in fibre. A non-vegetarian diet also includes meat, offering concentrated protein. Both can be balanced or unbalanced; variety and portion control matter more than the label."),
    ("Summer vs winter: how do daily routines change?", "Summer brings longer days, heat, and more outdoor activity, but needs sun and heat protection. Winter brings shorter days and cold, favouring indoor routines and warm clothing. Adjust clothing, hydration, and activity timing to the season."),
    ("Library vs internet for research: which should I use?", "Libraries offer checked, organised sources and quiet study space, but limited hours and copies. The internet offers speed and breadth, but mixed reliability. Use the internet to discover topics, and library or trusted sources to verify important facts."),
    ("Saving files locally vs in the cloud: which is safer?", "Local files are under your control and work offline, but can be lost if the device breaks. Cloud files are reachable from anywhere and backed up by the provider, but need internet and trust in the service. Keeping both, with a local backup of cloud files, is safest for important work."),
    ("Short-term goals vs long-term goals: what is the difference?", "Short-term goals are achievable in days or weeks and give quick motivation. Long-term goals take months or years and give direction. Break each long-term goal into short-term steps so progress stays visible."),
    ("Team sports vs individual sports: how do they compare?", "Team sports build cooperation, communication, and shared responsibility. Individual sports build self-discipline and let you progress at your own pace. Choose team sports if you enjoy group energy; choose individual sports if you prefer personal targets."),
    ("Printed books vs e-books: which should I choose?", "Printed books need no battery, are easy on the eyes, and are simple to share. E-books are portable, searchable, and can hold a whole library in one device. Choose print for comfort and focus; choose e-books for travel and quick searching."),
    ("Cooking at home vs eating out: how do they compare?", "Cooking at home is usually cheaper and lets you control ingredients and portions. Eating out saves time and offers variety, but costs more and can be less healthy. Cook at home for routine meals; eat out occasionally for convenience or celebration."),
    ("Fixed schedule vs flexible schedule for work: which is better?", "A fixed schedule gives routine and clear boundaries, but little freedom for personal needs. A flexible schedule adapts to life, but needs self-discipline to finish work. Choose fixed for structure; choose flexible if you manage time well."),
    ("Learning from a teacher vs self-learning: which is better?", "A teacher gives structure, feedback, and motivation, but costs money and follows their pace. Self-learning is cheap and flexible, but mistakes can go unnoticed. Combine both: learn basics yourself and seek a teacher for feedback on hard parts."),
    ("Bus vs train for long travel: how do they compare?", "Buses reach more small places and can be cheaper, but are slower and affected by traffic. Trains are usually faster, smoother, and roomier on long routes, but serve fixed stations. Choose a bus for reach and price; choose a train for comfort and speed."),
    ("Saving in a bank vs keeping cash at home: which is better?", "Bank savings are safer from theft and may earn interest, but need an account and access rules. Cash at home is instantly available, but earns nothing and can be lost. Keep only a small emergency amount at home and the rest in a bank."),
    ("Day school vs boarding school: how do they differ?", "Day school lets children live at home with family support, but travel takes daily time. Boarding school builds independence and full campus life, but means living away from family. The choice depends on distance, family needs, and the child's readiness."),
    ("Manual work vs office work: how do they compare?", "Manual work is physical, often outdoors or in workshops, and shows visible results. Office work is mainly mental and screen-based, with set hours. Choose based on your skills, health, and whether you prefer physical activity or desk-based tasks."),
]
bank_examples("v6_concept", [(f"What is {t}? Explain in simple words.", a) for t,a in CONCEPTS], 3)
bank_examples("v6_howto", HOWTO, 3)
bank_examples("v6_compare2", COMPARISONS, 3)
# -*- coding: utf-8 -*-
"""General chat bank for dataset expansion.

ROMAN_QA: Roman Urdu question-answer pairs.
ENGLISH_QA: English question-answer pairs on similar themes,
with different questions (not translations of the Roman pairs).
No links, no live or current facts.
Health answers are general information only, with no diagnosis
and no prescription.
"""

ROMAN_QA = [
    # --- Rozmarra zindagi ---
    ("Subah jaldi uthne ki aadat kaise banayen?", "Roz aik hi waqt par soyen aur uthen, alarm bistar se door rakhen, aur uthte hi roshni me ayen. Pehle haftay mushkil lagega, phir jism khud usi waqt jaghne lagega."),
    ("Din ka plan kaise banaya jaye?", "Subah teen sab se ahem kaam likh len aur pehle wahi mukammal karen. Baqi chhote kaam baad me rakhen taake din bhar tawajjo bikhri na rahe."),
    ("Waqt ki qadar kaise seekhen?", "Har kaam ke liye waqt muqarrar karen aur ghair zaroori mobile istemal kam karen. Jo kaam do minute me ho jaye, use taalna band kar den."),
    ("Gussa kam karne ka asan tareeqa kya hai?", "Gusse ke waqt foran jawab na den, gehri saans len aur thodi der ke liye jagah badal len. Sakoon se baat karne se masla aksar jaldi hal ho jata hai."),
    ("Doston ke saath taluq kaise behtar rakhen?", "Sunein zyada aur bolen kam, waada pura karen aur mushkil waqt me saath den. Chhoti chhoti baaton par narazgi dil me na rakhen."),
    ("Ghar walon ke saath waqt kaise guzaren?", "Khane ke waqt mobile door rakhen aur sab ke saath baith kar baat karen. Haftay me aik din sab mil kar koi saada si sar garmi rakhen."),
    ("Neend behtar karne ke liye kya karen?", "Sone se aik ghanta pehle mobile aur TV band kar den, kamra thanda aur andhera rakhen. Roz aik hi waqt par sona neend ko behtar karta hai."),
    ("Mobile ki aadat kaise kam karen?", "Ghair zaroori notifications band karen aur mobile ko kaam ke waqt doosre kamray me rakhen. Roz screen time dekh kar ahista ahista kam karen."),
    ("Kitab parhne ki aadat kaise dalen?", "Roz sirf das safhay parhne se shuru karen aur kitab bistar ke paas rakhen. Dilchasp mauzu chunen, aadat khud ban jayegi."),
    ("Safai ka khayal roz kaise rakhen?", "Har cheez ki aik muqarrar jagah bana len aur istemal ke baad wahi rakhen. Roz paanch minute safai karne se gandagi jama nahi hoti."),
    ("Mehman aye to kya karna chahiye?", "Khush dili se isteqbal karen, paani aur chai pesh karen aur tawajjo se baat sunen. Ghar saada ho tab bhi mehmaan nawazi dil se hoti hai."),
    ("Barish ke mausam me kya ehtiyat karen?", "Geeli sarak par ahista chalen, bijli ke khambon aur taaron se door rahen. Ghar ki naaliyan saaf rakhen taake paani khara na ho."),
    ("Garmi me loo se kaise bachen?", "Zyada paani piyen, dopahar ki tez dhoop me bahar kam niklen aur halke rang ke kapray pehnen. Sar dhakna bhi madad karta hai."),
    ("Sardi me garam kaise rahen?", "Teh dar teh kapray pehnen, garam mashroob piyen aur kamray me hawa ka guzar bhi rakhen. Ooni kapray, jo aksar kapas ke kapron se zyada garam hote hain, faida dete hain."),
    ("Rozmarra me paani kitna peena chahiye?", "Aam tor par din bhar me chhe se aath glass paani munasib rehta hai, lekin garmi aur mehnat me zyada zaroorat hoti hai. Pyaas lage to paani zaroor piyen."),
    ("Subah ka nashta kyun zaroori hai?", "Nashta din ki tawanai deta hai aur tawajjo behtar rakhta hai. Anda, doodh ya daliya jaisi saada cheez bhi kafi hoti hai."),
    ("Thakan door karne ka tareeqa kya hai?", "Thodi der araam karen, paani piyen aur halki sair karen. Agar thakan roz barqarar rahe to neend aur khurak par tawajjo den."),
    ("Acha din guzarne ki nishani kya hai?", "Jab ahem kaam waqt par ho jayen aur dil mutmain ho to din acha guzra. Chhoti kamyabiyon par shukar karna bhi aadat bana len."),

    # --- Parhai advice ---
    ("Imtihan ki tayyari kaise karen?", "Syllabus ko chhote hisson me baant kar roz thoda thoda parhen. Aakhri dinon me sirf dohraai karen, naya mauzu na shuru karen."),
    ("Parhai me tawajjo kaise barhayen?", "Mobile band kar ke 25 minute parhen, phir 5 minute araam karen. Saaf aur khamosh jagah tawajjo barhati hai."),
    ("Notes kaise banayen ke yaad rahen?", "Apne alfaaz me mukhtasar points likhen aur ahem baaton ko numaya karen. Notes ko haftay me aik baar dohra lena yaad pakka karta hai."),
    ("Ratta lagana behtar hai ya samajhna?", "Samajh kar parhna zyada der tak yaad rehta hai. Pehle concept samjhen, phir apne alfaaz me kisi ko samjhayen."),
    ("Math kamzor hai, kya karon?", "Roz thode sawal hal karen aur galtiyon ki wajah likhen. Bunyadi cheezen pakki hon to mushkil sawal bhi asan lagte hain."),
    ("English behtar kaise karen?", "Roz thoda parhen, naye alfaaz jumlon me istemal karen aur bolne ki mashq karen. Galti se darna band karen, mashq se hi rawani aati hai."),
    ("Urdu adab parhne ka faida kya hai?", "Urdu adab zuban ko nikhaarta hai aur soch ko wasee karta hai. Afsana aur shayari se alfaaz ka zakheera barhta hai."),
    ("Group study faida mand hai ya akelay parhna?", "Dono ke faide hain. Mushkil mauzu group me samajhna asan hota hai, lekin dohraai akelay behtar hoti hai."),
    ("Parhai ka timetable kaise banayen?", "Mushkil mazmoon us waqt rakhen jab dimagh taza ho, aur har mazmoon ko roz thoda waqt den. Araam ka waqt bhi timetable me shamil karen."),
    ("Imtihan ke din ghabrahat kaise kam karen?", "Waqt par pohanchain, gehra saans len aur pehle asan sawal hal karen. Tayyari achi ho to ghabrahat khud kam ho jati hai."),
    ("Homework waqt par kaise mukammal karen?", "Ghar aate hi thoda araam kar ke pehle homework karen, phir khel ya mobile. Kaam ko chhote hisson me baantna asan rehta hai."),
    ("Ustad se sawal poochhne me jhijhak hoti hai, kya karon?", "Sawal pehle copy par likh len, phir class ke baad poochh len. Sawal poochhna kamzori nahi, seekhne ki nishani hai."),
    ("Library se faida kaise uthayen?", "Mauzu se mutaliq kitaben chun kar ahem safhay notes me likhen. Library ka khamosh mahol tawajjo ke liye behtareen hai."),
    ("Online parhai me dil kaise lagayen?", "Muqarrar waqt aur jagah par baith kar parhen, lecture ke notes haath se likhen. Har lecture ke baad khud se chhota sa test len."),
    ("Yaad dasht behtar karne ka tareeqa kya hai?", "Parhi hui baat dohraen, kisi ko samjhayen aur neend poori karen. Thake hue dimagh se yaad kam hota hai."),
    ("Degree ke saath hunar seekhna kyun zaroori hai?", "Degree ke saath amli hunar rozgar ke mauqay barha deta hai. Computer, zuban ya koi technical hunar aaj kal bohat kaam aata hai."),
    ("Parhai me susti aye to kya karen?", "Chhota sa hadaf rakhen, masalan sirf do safhay, aur mukammal kar ke khud ko shabash den. Shuruaat hi sab se mushkil hoti hai."),
    ("Ache number kaise layen?", "Roz ki parhai, saaf likhai aur waqt par dohraai ache number dilati hai. Purane parchon ki mashq bhi bohat madad karti hai."),

    # --- Career advice ---
    ("Nokri dhoondhne ki shuruaat kaise karen?", "Apni salahiyat ke mutabiq shobay chunen, acha sa CV banayen aur roz kuch jagah darkhwast bhejen. Saath saath hunar bhi behtar karte rahen."),
    ("CV me kya likhna chahiye?", "Naam, rabta, taleem, hunar aur tajurba saaf aur mukhtasar likhen. Jhoot bilkul na likhen, interview me pakra jata hai."),
    ("Interview ki tayyari kaise karen?", "Company ke baare me maloomat len, aam sawalon ke jawab mashq karen aur waqt par pohanchain. Saaf libaas aur pur aitmaad lehja asar dalta hai."),
    ("Pehli nokri me kya seekhna chahiye?", "Kaam ka tareeqa, waqt ki pabandi aur team ke saath chalana seekhen. Sawal poochhne se na sharmayen, seekhna hi pehli nokri ka asal faida hai."),
    ("Apna karobar shuru karne se pehle kya sochen?", "Bazaar ki zaroorat, lagat aur nuqsan bardasht karne ki salahiyat pehle parakhen. Chhote paimane se shuru karna zyada mehfooz rehta hai."),
    ("Freelancing kaise shuru karen?", "Aik hunar pakka karen, apne kaam ke namoonay tayyar rakhen aur chhote kaam se shuru karen. Waqt par kaam dena hi achi saakh banata hai."),
    ("Tankhwah par baat kaise karen?", "Apne kaam aur bazaar ki sharah ki maloomat rakh kar sakoon se baat karen. Pehle apni qeemat wazeh karen, phir tankhwah ki baat karen."),
    ("Kaam ki jagah tanaza ho to kya karen?", "Sakoon se baat karen, zaati hamlay se bachen aur maslay ka hal tajweez karen. Zaroorat pare to baray afsar se madad len."),
    ("Hunar badalna ho to kya karen?", "Naya hunar roz thoda thoda seekhen aur purana kaam foran na chhoren. Jab naya hunar rozgar dene lage tab tabdeeli karen."),
    ("Computer seekhna career ke liye kyun zaroori hai?", "Aaj kal har daftar me computer istemal hota hai, is liye typing, email aur bunyadi software aana chahiye. Ye hunar nokri ke mauqay barha deta hai."),
    ("Waqt par daftar pohanchna kyun ahem hai?", "Waqt ki pabandi zimmedari ki nishani hai aur afsaron ka aitmaad barhati hai. Der se aana taraqqi ke mauqay kam kar deta hai."),
    ("Team me kaam kaise karen?", "Apna hissa waqt par mukammal karen, doosron ki madad karen aur maloomat chhupayen nahi. Achi team me har fard ki qadar hoti hai."),
    ("Taraqqi ke liye kya karna chahiye?", "Apne kaam me maharat barhayen, nayi zimmedari lene se na ghabrayen aur apne kaam ka record rakhen. Mehnat ke saath achi rawaiya bhi zaroori hai."),
    ("Nokri chhorne se pehle kya sochen?", "Doosri nokri ya bachat ka bandobast pehle kar len. Gusse me istifa dena aksar nuqsan deta hai."),
    ("Ghar baithe kaam karne ke faide kya hain?", "Safar ka waqt aur kharcha bachta hai aur ghar walon ko waqt milta hai. Lekin khud ko waqt ka paband rakhna zaroori hota hai."),
    ("Zaraat me career kaise banaya jaye?", "Gandum, kapas, makai aur gannay jaisi faslon ki maloomat aur jadeed tareeqay seekhen. Zaraat ki taleem aur amli tajurba dono kaam aate hain."),
    ("Hunar mand karigar ki qadar kyun barh rahi hai?", "Bijli, plumbing aur marammat jaisay kaamon ki hamesha zaroorat rehti hai. Acha karigar imaandari se acha rozgar kama sakta hai."),
    ("Career chunte waqt dil ki sunein ya paisay ki?", "Dono ka tawazun rakhen. Jis kaam me dil lage aur rozgar bhi mile, wahi der tak chal sakta hai."),

    # --- Sehat ki aam maloomat (diagnosis/prescription nahi) ---
    ("Roz kitni dair sair karni chahiye?", "Aam tor par roz tees minute tez sair sehat ke liye faida mand mani jati hai. Shuruaat kam waqt se kar ke ahista barhayen."),
    ("Mutawazan khurak kya hoti hai?", "Mutawazan khurak me roti ya chawal, daal ya gosht, sabzi, phal aur doodh sab munasib miqdaar me hon. Aik hi cheez zyada khana theek nahi."),
    ("Haath dhona kyun zaroori hai?", "Haath dhone se jaraseem kam hote hain aur bimariyan phailna rukti hain. Khana khane se pehle aur bahar se aane par sabun se haath dhoyen."),
    ("Danton ki hifazat kaise karen?", "Roz do baar brush karen aur meetha kam khayen. Dard ya soojan ho to dentist ko dikhana behtar hai."),
    ("Aankhon ki hifazat kaise karen?", "Mobile aur computer dekhte hue waqfay len aur roshni munasib rakhen. Nazar kamzor lage to aankhon ke doctor se muaina karwayen."),
    ("Wazan munasib rakhne ka tareeqa kya hai?", "Khurak me tawazun rakhen, meetha aur tali hui cheezen kam karen aur roz harkat karen. Achanak sakht parhez ke bajaye ahista tabdeeli behtar hai."),
    ("Paani peene ke faide kya hain?", "Paani jism ka darja hararat munasib rakhta hai aur hazmay me madad karta hai. Kam paani peene se thakan aur sar dard ho sakta hai."),
    ("Neend ki kami ke nuqsan kya hain?", "Neend kam ho to tawajjo, yaad dasht aur mizaj mutasir hote hain. Baray afraad ke liye aam tor par saat se aath ghantay neend munasib mani jati hai."),
    ("Dhoop me nikalne se kya faida hai?", "Thodi dair ki dhoop jism ke liye faida mand hoti hai, lekin tez dhoop me zyada der rehna nuqsan de sakta hai. Subah ya shaam ki halki dhoop behtar hai."),
    ("Sabzi aur phal khana kyun zaroori hai?", "Sabzi aur phal me vitamin aur resha hota hai jo hazmay aur sehat ke liye zaroori hai. Roz rang birangi sabzi khane ki koshish karen."),
    ("Cheeni zyada khane ke nuqsan kya hain?", "Zyada cheeni wazan barhati hai aur danton ko nuqsan pohanchati hai. Meethay mashroob kam karna sehat ke liye behtar hai."),
    ("Namak zyada khana kyun theek nahi?", "Zyada namak khoon ke dabao ke liye acha nahi mana jata. Khane me namak munasib rakhen aur bazaar ki namkeen cheezen kam khayen."),
    ("Warzish shuru karne se pehle kya khayal rakhen?", "Halki warzish se shuru karen aur jism ki taqat ke mutabiq barhayen. Koi purani takleef ho to pehle doctor se mashwara karna behtar hai."),
    ("Bukhar ho to aam tor par kya karna chahiye?", "Araam karen, paani piyen aur darja hararat dekhte rahen. Bukhar zyada ho, der tak rahe ya takleef barhe to doctor ko zaroor dikhayen."),
    ("Sar dard me aam ehtiyat kya hai?", "Araam karen, paani piyen aur tez roshni se bachen. Sar dard bar bar ho ya bohat tez ho to doctor se mashwara karen."),
    ("Mausam badalne par zukam se kaise bachen?", "Haath saaf rakhen, bheer me ehtiyat karen aur neend poori karen. Zukam barh jaye ya saans me takleef ho to doctor ko dikhayen."),
    ("Sehat mand rehne ki bunyadi aadaten kya hain?", "Mutawazan khurak, roz harkat, poori neend aur safai sehat ki bunyad hain. Tambaku aur nashay se door rehna bhi zaroori hai."),
    ("Doctor ke paas kab jana chahiye?", "Jab takleef barh jaye, der tak rahe ya rozmarra zindagi mutasir ho to doctor ko dikhana chahiye. Waqt par muaina aksar masla asan kar deta hai."),

    # --- Paisa aur bachat ---
    ("Bachat kaise shuru karen?", "Aamdani aate hi thodi raqam alag kar len, phir kharcha karen. Chhoti bachat bhi waqt ke saath bari ho jati hai."),
    ("Mahana budget kaise banayen?", "Aamdani aur tamam kharchay likhen, zaroori aur ghair zaroori kharchay alag karen. Har mah budget dekh kar galti sudharen."),
    ("Qarz se kaise bachen?", "Apni aamdani se zyada kharcha na karen aur ghair zaroori cheezon ke liye qarz na len. Qarz lena pare to wapsi ka plan pehle banayen."),
    ("Bazaar me kharidari kaise samajhdari se karen?", "List bana kar jayen aur list se bahar ki cheezen kam len. Qeemat muqabla karne se paisa bachta hai."),
    ("Bijli ka bill kaise kam karen?", "Ghair zaroori pankhay aur battiyan band rakhen aur kam bijli khane walay bulb istemal karen. AC ka darja hararat munasib rakhna bhi bill kam karta hai."),
    ("Bachon ko paisay ki qadar kaise sikhayen?", "Unhe chhoti bachat ki aadat dalen aur kharchay ka hisaab rakhna sikhayen. Apni misal se sikhana sab se asar dar hota hai."),
    ("Hungami fund kya hota hai?", "Hungami fund woh bachat hai jo achanak zaroorat, masalan bimari ya nokri jane par kaam aati hai. Ahista ahista kuch mah ke kharchay ke barabar jama karna acha hota hai."),
    ("Online kharidari me dhokay se kaise bachen?", "Sirf bharosay wali jagah se khariden, qeemat aur sharait gaur se parhen. Apni bank maloomat har kisi ko na den."),
    ("Sona kharidna bachat hai ya kharcha?", "Sona qeemat rakhta hai lekin banwai aur katoti me nuqsan ho sakta hai. Zaroorat aur maqsad soch kar hi khariden."),
    ("Ghar ka kharcha kaise control karen?", "Rashan ki list mahana banayen, fazool kharchi likhen aur har haftay hisaab dekhen. Chhote kharchay hi aksar budget bigaarte hain."),
    ("Tankhwah milte hi kya karna chahiye?", "Pehle bachat alag karen, phir zaroori bill aur rashan ka kharcha rakhen. Baqi raqam se mahana kharcha chalana asan ho jata hai."),
    ("Sasti cheez hamesha behtar hoti hai?", "Nahi, bohat sasti cheez jaldi kharab ho kar mehngi par sakti hai. Qeemat ke saath quality bhi dekhen."),
    ("Bank account kyun kholna chahiye?", "Bank me paisa mehfooz rehta hai aur hisaab saaf milta hai. Tankhwah aur bachat dono ke liye account faida mand hai."),
    ("Karobar me munafa kaise barhayen?", "Lagat kam rakhen, quality behtar karen aur gahak se acha rawaiya rakhen. Hisab kitab saaf rakhna munafay ki bunyad hai."),
    ("Udhar dene me kya ehtiyat karen?", "Sirf utna udhar den jitna nuqsan bardasht kar saken, aur raqam likh kar rakhen. Saaf baat cheet taluq bhi bachati hai."),
    ("Mehngai me guzara kaise karen?", "Zaroori cheezon ko pehle rakhen, fazool kharcha kam karen aur ghar par khana zyada banayen. Chhoti bachat mil kar bara farq dalti hai."),

    # --- Technology ---
    ("Mobile ki battery zyada dair kaise chalaye?", "Screen ki roshni kam rakhen, ghair zaroori apps band karen aur location sirf zaroorat par on karen. Battery saver mode bhi madad karta hai."),
    ("Mazboot password kaise banayen?", "Lamba password rakhen jis me haroof, adad aur nishan hon, aur har account ka alag password ho. Apna naam ya tareekh paidaish password me na rakhen."),
    ("Internet par dhokay se kaise bachen?", "Na maloom link par click na karen aur apna code kisi ko na batayen. Koi inaam ka lalach de to pehle tasdeeq karen."),
    ("Computer slow ho jaye to kya karen?", "Ghair zaroori programs band karen, fazool files saaf karen aur computer dobara chalayen. Zyada masla ho to mahir ko dikhayen."),
    ("Wi-Fi slow kyun hota hai?", "Router door ho, deewaren zyada hon ya bohat se log aik saath istemal kar rahe hon to raftaar kam hoti hai. Router ko darmiyan jagah rakhna behtar hai."),
    ("Mobile me jagah kaise khali karen?", "Purani tasveeren aur videos computer ya memory card me muntaqil karen aur ghair zaroori apps hata den. Cache saaf karne se bhi jagah banti hai."),
    ("Email likhne ka sahi tareeqa kya hai?", "Mauzu wazeh likhen, mukhtasar aur adab se baat karen, aur bhejne se pehle parh len. Ghalat pata par email bhejna nuqsan de sakta hai."),
    ("Bachon ke mobile istemal par kaise nazar rakhen?", "Waqt muqarrar karen, umar ke mutabiq apps rakhen aur bachon se khul kar baat karen. Sirf rokna kafi nahi, samjhana bhi zaroori hai."),
    ("Data ka backup kyun zaroori hai?", "Mobile kharab ya gum ho jaye to tasveeren aur number backup se wapas mil jate hain. Ahem files ki doosri copy zaroor rakhen."),
    ("Online class ke liye kya chahiye?", "Acha internet, camera aur microphone, aur khamosh jagah chahiye. Class se pehle sab check kar lena waqt bachata hai."),
    ("Printer kaam na kare to kya dekhen?", "Kaaghaz, siyahi aur taar ka connection check karen, phir printer dobara chalayen. Aksar chhoti si baat se masla hal ho jata hai."),
    ("Social media ka sahi istemal kya hai?", "Apni zaati maloomat kam share karen aur har khabar par foran yaqeen na karen. Waqt muqarrar kar ke istemal karna behtar hai."),
    ("Computer seekhne ki shuruaat kahan se karen?", "Typing, file banana aur internet chalana pehle seekhen. Roz thodi mashq se computer asan lagne lagta hai."),
    ("Mobile garam kyun ho jata hai?", "Zyada dair game, tez dhoop ya kharab charger se mobile garam ho sakta hai. Garam ho to kuch dair istemal rok den."),
    ("Jhooti khabar kaise pehchanen?", "Khabar ka zariya dekhen aur doosri jagah se tasdeeq karen. Sirf headline parh kar aage bhejna theek nahi."),
    ("Charging ke waqt mobile istemal karna theek hai?", "Halka istemal theek hai lekin zyada garam ho to rok den. Asli charger istemal karna battery ke liye behtar hai."),

    # --- Ghar ke kaam ---
    ("Kapray dhone ka sahi tareeqa kya hai?", "Rang dar aur safed kapray alag dhoyen aur zyada garam paani har kapray par na istemal karen. Kapas ke kapray aam tor par asani se dhul jate hain."),
    ("Ghar ki safai ka asan schedule kya hai?", "Roz jharu aur bartan, haftay me aik baar gehra saaf karen. Kaam baant lene se safai bojh nahi lagti."),
    ("Bartanon ki badboo kaise door karen?", "Bartan garam paani aur sabun se dhoyen aur dhoop me sukhayen. Neembu ka chilka bhi badboo kam karta hai."),
    ("Fridge me khana kaise mehfooz rakhen?", "Khana dhak kar rakhen, kacha gosht neeche wale khane me rakhen aur purana khana pehle istemal karen. Fridge ki safai bhi waqt par karen."),
    ("Pankha aur cooler ki dekh bhaal kaise karen?", "Mausam shuru hone se pehle safai aur tail check karen. Cooler ka paani badalte rehne se badboo nahi aati."),
    ("Deewar par seelan aye to kya karen?", "Paani ke risaav ki wajah pehle dhoonden aur use theek karwayen. Sirf rang karne se seelan wapas aa jati hai."),
    ("Bijli jaye to ghar me kya ehtiyat karen?", "Mombatti ehtiyat se jalayen, fridge baar baar na kholen aur bijli wapas aane par aalaat check karen. Bachon ko aag se door rakhen."),
    ("Kapron me keera lagne se kaise bachen?", "Kapray saaf aur khushk kar ke rakhen, darmiyan me neem ke pattay ya khushboo wali goliyan rakhen. Waqt waqt par dhoop lagana bhi faida deta hai."),
    ("Chhoti marammat khud kaise seekhen?", "Pehle auzaar pehchanna seekhen aur asan kaam se shuru karen. Bijli ka kaam mahir se karwana hi mehfooz hai."),
    ("Ghar me pauday kaise lagayen?", "Dhoop wali jagah chunen, mitti naram rakhen aur paani munasib den. Zyada paani bhi pauday ko nuqsan deta hai."),
    ("Rashan mehfooz kaise rakhen?", "Gandum ka aata, chawal aur daalen band dabbon me khushk jagah rakhen. Purana rashan pehle istemal karen taake kharab na ho."),
    ("Bawarchi khana saaf kaise rakhen?", "Khana pakane ke baad choolha aur satah saaf kar den aur kachra roz bahar phenken. Safai se keere aur bimari dono kam hote hain."),

    # --- Safar ---
    ("Safar se pehle kya tayyari karen?", "Zaroori kagazaat, paisay aur dawaaiyan alag bag me rakhen aur mausam ke mutabiq kapray len. Ghar band karne se pehle bijli paani check kar len."),
    ("Lamba safar asan kaise banayen?", "Halka khana aur paani saath rakhen, waqfay se tangen hilaen aur araam dah libaas pehnen. Neend poori kar ke safar shuru karen."),
    ("Bus ya train me samaan kaise mehfooz rakhen?", "Qeemti cheezen apne paas rakhen aur bag par naam likh len. Ajnabi ke diye hue khane se ehtiyat karen."),
    ("Pahari ilaqay ke safar me kya khayal rakhen?", "Garam kapray saath rakhen, mausam ki maloomat len aur tang raston par ehtiyat karen. Paani aur khushk khana bhi rakhen."),
    ("Gaon jane par kya le jana chahiye?", "Mausam ke mutabiq kapray, zaroori dawaaiyan aur torch le jayen. Wahan ke logon ke liye chhota sa tohfa acha lagta hai."),
    ("Safar me bachat kaise karen?", "Pehle se plan banayen, muqami khana khayen aur ghair zaroori kharidari se bachen. Group me safar karne se kharcha bant jata hai."),
    ("Raaste me gaari kharab ho jaye to kya karen?", "Gaari mehfooz jagah khari karen, ishara lagayen aur madad ke liye qareebi workshop se rabta karen. Ghabrahat me ghalat faisla na karen."),
    ("Bachon ke saath safar kaise asan karen?", "Un ke liye khana, paani aur khel ki cheez rakhen aur waqfay lete rahen. Bachon ko apne paas rakhen, bheer me haath pakren."),
    ("Nayi jagah ja kar raasta kaise yaad rakhen?", "Ahem nishaniyan yaad rakhen aur muqami logon se adab se poochhen. Hotel ya ghar ka pata likh kar jeb me rakhen."),
    ("Safar ke dauran sehat ka khayal kaise rakhen?", "Saaf paani piyen, halka khana khayen aur neend poori karen. Tabiyat kharab lage to araam karen aur zaroorat par doctor ko dikhayen."),

    # --- Khana pakana basics ---
    ("Chawal khilay hue kaise pakayen?", "Chawal bhigo kar pakayen aur paani ki miqdaar munasib rakhen. Pakne ke baad kuch dair dhak kar rakhen, daana alag rahega."),
    ("Daal jaldi kaise galti hai?", "Daal bhigo kar pakayen aur namak aakhir me dalen. Pressure cooker me daal jaldi gal jati hai."),
    ("Roti naram kaise banti hai?", "Aata naram goondhen aur kuch dair dhak kar rakhen. Tawa garam ho to roti achi phoolti hai."),
    ("Gandum ke aatay ki roti sehat ke liye kaisi hai?", "Gandum ka aata resha rakhta hai aur pait ke liye acha mana jata hai. Chokar wala aata zyada faida mand hota hai."),
    ("Aloo ki sabzi asan tareeqay se kaise banayen?", "Aloo kaat kar masalay ke saath halki aanch par pakayen aur darmiyan me hilaen. Aakhir me hara dhaniya dalne se zaiqa barhta hai."),
    ("Makai ki roti kaise banayi jati hai?", "Makai ke aatay ko garam paani se goondhen aur haath se thap thap kar roti banayen. Saag ke saath makai ki roti bohat mazay ki lagti hai."),
    ("Gannay ka ras kyun pasand kiya jata hai?", "Gannay ka ras meetha aur thanda hota hai, garmi me log shauq se peete hain. Saaf jagah se piya hua ras hi behtar hai."),
    ("Chai achi kaise banti hai?", "Paani ubal kar patti dalen, phir doodh aur cheeni munasib rakhen. Zyada ubalne se chai karwi ho sakti hai."),
    ("Anda ubalna kitni dair chahiye?", "Aam tor par anda das se barah minute ubalne se sakht ho jata hai. Zyada ubalne se zardi ke gird sabz halqa ban sakta hai."),
    ("Sabzi ke vitamin kaise bachen?", "Sabzi zyada dair na pakayen aur kaatne ke baad der tak paani me na rakhen. Halki aanch par dhak kar pakana behtar hai."),
    ("Namak zyada ho jaye to kya karen?", "Thoda paani ya aata ka pera dal kar kuch dair pakayen, namak kam mehsoos hoga. Aloo ka tukra bhi namak jazb kar leta hai."),
    ("Khana garam kaise rakhen?", "Khana dhak kar rakhen aur zaroorat par dobara garam karen. Bar bar garam karne se zaiqa aur ghizaiyat kam hoti hai."),
]

ENGLISH_QA = [
    # --- Everyday life ---
    ("How can I make my mornings less rushed?", "Prepare your clothes and bag the night before and wake up fifteen minutes earlier than you think you need. A calm start usually makes the whole day feel easier."),
    ("What is a simple way to keep a tidy room?", "Give every item a fixed place and spend five minutes putting things back each evening. Small daily effort prevents a big mess from building up."),
    ("How do I stop procrastinating on small tasks?", "Start with just two minutes of work and remove distractions from sight. Beginning is usually the hardest part, and momentum follows quickly."),
    ("How can I be a better listener?", "Put your phone away, let the other person finish, and repeat the main point in your own words. People open up when they feel truly heard."),
    ("What makes a good daily routine?", "A good routine has fixed times for sleep, work, meals, and rest, but stays flexible enough for surprises. It should support your life, not control it."),
    ("How can I remember people's names?", "Repeat the name once when you hear it and connect it with something you notice about the person. Using the name again in conversation helps it stick."),
    ("What should I do when I feel overwhelmed?", "Write everything down, pick the single most important task, and do only that first. A short walk and a glass of water also help clear the mind."),
    ("How can I make weekends more restful?", "Plan one enjoyable activity and leave some time completely unscheduled. Rest works best when it is not filled with chores."),
    ("How do I build a reading habit?", "Keep a book where you relax and read a few pages at the same time each day. Choosing topics you enjoy matters more than reading difficult books."),
    ("What is a polite way to say no?", "Thank the person, give a brief honest reason, and avoid long excuses. A clear and kind no protects both your time and the relationship."),
    ("How can I keep my desk organized?", "Keep only daily items on the desk and store the rest in drawers or boxes. Clearing the desk at the end of the day makes the next morning easier."),
    ("Why is punctuality important in daily life?", "Being on time shows respect for other people's time and reduces stress for everyone. It also builds trust in both personal and professional life."),
    ("How can I spend less time on my phone?", "Turn off non-essential notifications and keep the phone in another room while working. Checking your screen time weekly helps you stay aware."),
    ("What is a good way to start a conversation?", "Ask an open question about something you both share, such as the place or the event. Listening carefully matters more than talking a lot."),
    ("How do I keep plants alive indoors?", "Place them where they get suitable light and water only when the soil feels dry. Most indoor plants die from too much water, not too little."),
    ("How can I improve my handwriting?", "Slow down, hold the pen comfortably, and practice a few lines daily. Clear letter shapes matter more than fancy style."),

    # --- Study advice ---
    ("How should I revise before an exam?", "Review your notes in short sessions, test yourself with past questions, and focus on weak topics. Sleep well the night before instead of studying all night."),
    ("What is the best way to memorize vocabulary?", "Learn words in sentences rather than alone and review them after a day, then after a week. Using a new word in speaking fixes it in memory."),
    ("How can I concentrate while studying at home?", "Choose a quiet corner, keep your phone in another room, and study in focused blocks with short breaks. A clear desk also helps the mind settle."),
    ("Should I make notes by hand or on a computer?", "Handwritten notes often help memory because you summarize in your own words. A computer is better when you need to search or share notes quickly."),
    ("How do I prepare for a class presentation?", "Know your main points, practice aloud a few times, and prepare simple slides. Speaking slowly and looking at the audience makes a strong impression."),
    ("What if I do not understand a lesson?", "Mark the exact point where you got lost and ask your teacher or a classmate about it. Small doubts grow if they are left for too long."),
    ("How can I improve my essay writing?", "Plan your points before writing, keep each paragraph to one idea, and read the essay aloud at the end. Simple clear sentences are better than complicated ones."),
    ("How much should a student study each day?", "It depends on the class and the person, but regular daily study beats rare long sessions. Quality and revision matter more than raw hours."),
    ("How do I choose subjects for higher studies?", "Consider your interest, your strengths, and the careers each subject opens. Talking to teachers and senior students gives a realistic picture."),
    ("What is active recall in studying?", "Active recall means closing the book and trying to remember or explain what you studied. It reveals gaps far better than re-reading notes."),
    ("How can I learn a new language faster?", "Listen and speak a little every day, learn common words first, and do not fear mistakes. Short daily practice beats one long weekly session."),
    ("Why do students forget what they studied?", "Memory fades without revision, especially when material was only read once. Spaced review over several days makes learning last."),
    ("How should I use past papers?", "Solve them under timed conditions, then check answers and note repeated mistakes. Past papers also show which topics examiners ask most."),
    ("What is a good study group size?", "Three to five students usually works well, as everyone gets a chance to speak. Larger groups often drift into unrelated talk."),
    ("How can I stay motivated during a long course?", "Set small weekly goals and track your progress visibly. Reminding yourself why you started also helps on difficult days."),
    ("How do I balance study and rest?", "Plan breaks into your timetable and protect your sleep. A rested mind learns faster than a tired one pushing for extra hours."),

    # --- Career advice ---
    ("How do I write a strong resume?", "Keep it to one or two pages, highlight relevant skills and results, and tailor it to each job. Honest, clear writing beats long lists of duties."),
    ("What should I ask at the end of an interview?", "Ask about the team's current priorities and how success in the role is measured. Thoughtful questions show genuine interest in the work."),
    ("How can I grow in my current job?", "Master your core tasks, volunteer for new responsibilities, and keep a record of your achievements. Learning from senior colleagues also speeds growth."),
    ("Is it better to specialize or stay general?", "Specialists are valued for depth, while generalists adapt easily to change. Many people do best by building one strong skill plus broad basics."),
    ("How do I handle a difficult manager?", "Stay professional, communicate clearly in writing when needed, and focus on the work itself. If problems continue, use proper channels rather than gossip."),
    ("What skills do employers value most?", "Communication, reliability, problem solving, and basic computer skills are valued almost everywhere. A willingness to learn often matters as much as experience."),
    ("How should I prepare for a promotion discussion?", "Gather examples of your results, know the requirements of the next role, and speak calmly about your readiness. Ask what else you should improve."),
    ("How can I network without feeling awkward?", "Start by helping others and asking genuine questions about their work. Keeping in touch occasionally matters more than collecting contacts."),
    ("What should a freelancer charge clients?", "Calculate your time, expenses, and the value of the work, then set a rate you can sustain. Charging too little usually leads to burnout."),
    ("How do I switch careers safely?", "Learn the new field while keeping your current income, build a small portfolio, and save a cushion. A gradual move is safer than a sudden jump."),
    ("Why is teamwork important at work?", "Most results depend on several people, so sharing information and meeting your commitments keeps projects moving. Good teamwork also makes work more enjoyable."),
    ("How can I manage work stress?", "Prioritize tasks, take short breaks, and speak up early when workload becomes unrealistic. Sleep and exercise protect your ability to cope."),
    ("What makes a good leader?", "A good leader listens, sets clear goals, gives credit fairly, and takes responsibility for mistakes. Trust grows from consistency more than speeches."),
    ("How do I ask for feedback at work?", "Ask specific questions about a recent task and listen without defending yourself. Thank the person and act on what is useful."),
    ("Should I start a business alone or with a partner?", "A partner brings skills and shared risk, but decisions and profits must be shared. Choose someone whose strengths complement yours and agree terms in writing."),
    ("How can students gain work experience?", "Internships, volunteering, and small projects all build practical skills. Even unpaid experience helps if it teaches real work habits."),

    # --- General health information (no diagnosis or prescription) ---
    ("Why is breakfast considered important?", "Breakfast refuels the body after the night and supports concentration during the morning. A simple meal with protein and whole grains works well."),
    ("How much exercise do adults generally need?", "Health guidance commonly suggests about thirty minutes of moderate activity on most days. Walking briskly is an easy way to reach that level."),
    ("What are the benefits of drinking enough water?", "Water supports digestion, temperature control, and concentration. Thirst, headache, and tiredness can be signs of drinking too little."),
    ("How can I protect my eyes from screens?", "Follow the habit of looking away regularly, keep the screen at a comfortable distance, and adjust brightness. Persistent eye strain deserves a professional check."),
    ("Why is sleep important for health?", "Sleep supports memory, mood, and the immune system. Most adults feel and function best with seven to eight hours a night."),
    ("What does a balanced plate look like?", "Half vegetables or salad, a quarter protein such as lentils or meat, and a quarter grains like rice or bread is a common guide. Variety across the week matters too."),
    ("How can I reduce sugar in my diet?", "Cut sweet drinks first, check labels, and keep desserts occasional rather than daily. Your taste adjusts within a few weeks."),
    ("Why should we wash hands with soap?", "Soap removes germs that water alone may leave behind, reducing common infections. Washing before meals and after coming home is a key habit."),
    ("What are simple ways to care for teeth?", "Brush twice a day, limit sticky sweets, and visit a dentist for pain or swelling. Cleaning between teeth also protects the gums."),
    ("How does regular walking help the body?", "Walking supports heart health, mood, weight control, and sleep. It is gentle on joints and needs no special equipment."),
    ("Why is too much salt a concern?", "High salt intake is linked with raised blood pressure in many people. Cooking at home makes it easier to control salt."),
    ("What should I do if a fever lasts several days?", "Rest, drink fluids, and seek medical advice if the fever is high, lasts, or comes with worrying symptoms. A doctor can judge the cause properly."),
    ("How can I sit correctly at a desk?", "Keep feet flat, back supported, and the screen at eye level. Standing or walking briefly every half hour reduces stiffness."),
    ("Why are fruits and vegetables recommended daily?", "They provide fiber, vitamins, and minerals that grains and meat lack. Eating different colors across the week covers more nutrients."),
    ("How can I build a healthier routine gradually?", "Change one habit at a time, such as a daily walk, and keep it for a few weeks before adding another. Small steady steps last longer than sudden strict plans."),
    ("When should a person see a doctor promptly?", "Severe pain, breathing difficulty, or symptoms that worsen or persist should be checked promptly. Early attention often makes treatment simpler."),

    # --- Money and saving ---
    ("How can I start saving on a small income?", "Save a fixed small amount as soon as income arrives, before spending begins. Even a modest sum grows into a useful cushion over time."),
    ("What is an emergency fund?", "It is money set aside for unexpected needs such as illness or job loss. Building it gradually to cover a few months of expenses brings peace of mind."),
    ("How do I make a monthly budget?", "List your income, then fixed costs like rent and bills, then flexible spending. Reviewing the budget weekly keeps it realistic."),
    ("Why is borrowing for luxuries risky?", "Interest makes luxuries cost far more than their price, and repayments strain future income. Saving first is usually cheaper and calmer."),
    ("How can I cut grocery costs?", "Plan meals, shop with a list, and buy seasonal vegetables. Cooking at home most days saves more than any single discount."),
    ("What should I check before buying on installments?", "Check the total amount you will pay, the monthly burden, and what happens if you miss a payment. A low monthly figure can hide a high total cost."),
    ("How do I teach children about money?", "Give small amounts to manage, encourage saving for a goal, and explain choices while shopping. Children learn most from watching adults."),
    ("Is keeping cash at home a good idea?", "Small amounts for daily needs are fine, but larger savings are safer in a bank account. Bank records also help track your money."),
    ("How can a small shop increase profit?", "Control waste, keep popular items in stock, price fairly, and treat customers well. Accurate daily accounts show where money leaks."),
    ("What is the difference between needs and wants?", "Needs are essentials like food, rent, and medicine, while wants are extras that can wait. Sorting spending this way clarifies priorities."),
    ("How can I avoid impulse buying?", "Wait a day before buying non-essential items and shop with a list. Most impulses fade once the moment passes."),
    ("Why should I track small expenses?", "Small daily spending adds up to a large monthly sum. Writing it down for one month often reveals easy savings."),
    ("How do I plan for a big purchase?", "Set a target amount, save a fixed sum monthly, and compare options while you save. Paying in full usually beats paying interest."),
    ("What are signs of an online money scam?", "Promises of quick profit, pressure to act fast, and requests for codes or bank details are warning signs. Verify through official channels before paying anything."),
    ("How can families save on utility bills?", "Switch off unused lights and fans, fix leaking taps, and use efficient bulbs. Small habits across the household add up."),
    ("Should I lend money to friends?", "Only lend what you can afford to lose, and agree repayment terms clearly in advance. Clear words protect both money and friendship."),

    # --- Technology ---
    ("How can I make my phone battery last longer?", "Lower screen brightness, close unused apps, and turn off location when it is not needed. An old battery may simply need replacement."),
    ("What makes a password strong?", "Length matters most, along with a mix of letters, numbers, and symbols. Use a different password for every important account."),
    ("How do I spot a fake message or email?", "Check the sender address, watch for urgent threats or prize offers, and never share verification codes. When in doubt, contact the organization directly."),
    ("Why does my computer become slow over time?", "Too many startup programs, a nearly full disk, and outdated software are common causes. Cleaning files and updating usually helps."),
    ("How can I improve home Wi-Fi coverage?", "Place the router centrally and away from thick walls and metal objects. Restarting it occasionally also clears minor faults."),
    ("What is cloud storage used for?", "It keeps copies of files on remote servers so they survive device loss and can be opened from anywhere. It is especially useful for photos and documents."),
    ("How should I write a professional email?", "Use a clear subject, greet politely, state your point briefly, and proofread before sending. Attachments should be mentioned in the message."),
    ("How can parents guide children's screen time?", "Set time limits, choose age-appropriate content, and talk openly about online safety. Shared rules work better than secret monitoring."),
    ("Why is backing up data important?", "Phones break and get lost, but a backup restores photos, contacts, and documents. Automatic backup removes the need to remember."),
    ("What do I need for online classes?", "A stable connection, a camera and microphone, and a quiet place are the basics. Testing everything before class avoids last-minute trouble."),
    ("How do I free space on my phone?", "Move photos and videos to a computer or card, delete unused apps, and clear app caches. Large messaging attachments often take surprising space."),
    ("How can I use social media wisely?", "Share personal details sparingly, verify news before forwarding, and limit daily time. Remember that posts can be copied beyond your control."),
    ("What is the first step to learning computers?", "Start with typing, creating files, and using a browser and email. Short daily practice builds confidence quickly."),
    ("Why does a phone heat up while charging?", "Fast charging and heavy use during charging both produce heat. Removing the cover and pausing games helps it cool."),
    ("How can I check if news is genuine?", "Look for the original source and see whether trusted outlets report the same story. Sensational headlines deserve extra caution."),
    ("What should I do before selling an old phone?", "Back up your data, sign out of accounts, and reset the device to factory settings. Remove the SIM and memory card as well."),

    # --- Home tasks ---
    ("How should I wash colored and white clothes?", "Wash them separately so colors do not stain whites, and check labels for water temperature. Cotton clothes generally wash easily in normal water."),
    ("What is an easy weekly cleaning plan?", "Do small daily tasks like dishes and sweeping, then one deeper clean each week. Sharing tasks among family members keeps it light."),
    ("How do I keep a kitchen free of pests?", "Store food in closed containers, wipe spills quickly, and take rubbish out daily. Cleanliness removes what pests come for."),
    ("How should food be stored in a fridge?", "Cover cooked food, keep raw meat on the lowest shelf, and use older items first. Regular cleaning prevents smells and spoilage."),
    ("How can I remove stains from clothes?", "Treat the stain quickly, test any cleaner on a hidden corner, and avoid hot water until the stain is out. Some stains need repeated gentle washing."),
    ("What causes damp walls at home?", "Leaking pipes, rain seeping through cracks, and poor ventilation are common causes. Fixing the water source matters more than repainting."),
    ("How do I care for houseplants?", "Match light and watering to the plant type and ensure pots drain well. Yellow leaves often mean too much water."),
    ("How can I organize a small kitchen?", "Group items by use, keep daily tools within reach, and store rarely used items higher up. Clear containers make contents easy to see."),
    ("What should I do during a power cut?", "Use candles carefully away from curtains and children, keep the fridge closed, and unplug sensitive appliances. A torch is safer than a flame."),
    ("How do I store grains and pulses safely?", "Keep them in dry, sealed containers away from moisture and check them regularly. Using older stock first prevents waste."),
    ("How can I fix a dripping tap?", "Turn off the water supply, open the tap head, and replace the worn washer. If the problem continues, a plumber can check the valve."),
    ("Why does a room need ventilation?", "Fresh air removes moisture, cooking smells, and stale air, keeping the room healthier. Opening windows daily for a while helps a lot."),

    # --- Travel ---
    ("What should I pack for a short trip?", "Pack clothes for the weather, essential documents, medicines, and a phone charger. Keeping valuables in hand luggage is safer."),
    ("How can I make a long bus journey comfortable?", "Wear loose clothes, carry water and light snacks, and move your legs during stops. A small cushion can help your neck."),
    ("How do I keep luggage safe while traveling?", "Keep valuables with you, label bags with your name and number, and avoid showing cash openly. Locking bags adds basic protection."),
    ("What should I know before visiting mountains?", "Weather changes quickly, so carry warm layers and rain protection. Walk carefully on narrow paths and carry water and dry food."),
    ("How can I travel on a small budget?", "Plan early, use local transport, eat where local people eat, and limit souvenir shopping. Traveling with companions shares many costs."),
    ("What if my vehicle breaks down on the road?", "Move it to a safe place, warn other traffic, and contact a nearby workshop or help service. Staying calm leads to better decisions."),
    ("How do I travel comfortably with children?", "Carry snacks, water, and a small toy or book, and take regular breaks. In crowds, hold children's hands firmly."),
    ("How can I find my way in a new city?", "Note landmarks, keep your hotel address written down, and ask local people politely. Maps on the phone help when signal is available."),
    ("What health precautions help during travel?", "Drink safe water, eat freshly cooked food, and rest enough between journeys. Carry basic medicines you personally use."),
    ("Why should I inform family about travel plans?", "Sharing your route and expected return helps them reach you in an emergency. It also gives everyone peace of mind."),

    # --- Cooking basics ---
    ("How do I cook rice so grains stay separate?", "Rinse or soak the rice, use the right amount of water, and let it rest covered after cooking. Stirring too much makes rice sticky."),
    ("How can lentils cook faster?", "Soaking them beforehand and using a pressure cooker both save time. Adding salt near the end can also help them soften."),
    ("What makes flatbread soft?", "Knead the dough soft, rest it covered for a while, and cook on a properly hot pan. Brushing a little oil or ghee keeps it tender."),
    ("Why is whole wheat flour considered healthy?", "It contains fiber that supports digestion and keeps you full longer. Flour with bran is generally more nutritious than refined flour."),
    ("How do I make a simple potato curry?", "Cook cubed potatoes with onion, tomato, and basic spices on low heat until tender. Fresh coriander at the end improves the flavor."),
    ("What is cornmeal bread eaten with?", "Corn bread pairs well with leafy greens such as mustard greens and a little butter. It is a traditional winter combination in Punjab."),
    ("Why do people enjoy sugarcane juice?", "It is sweet, refreshing, and cooling in hot weather. Juice from a clean stall is the safer choice."),
    ("How do I make a good cup of tea?", "Boil water, add tea leaves, then milk and sugar to taste without over-boiling. Over-boiling can make tea bitter."),
    ("How long should eggs boil?", "About ten to twelve minutes gives firm eggs, while less time keeps the yolk soft. Cooling them in water makes peeling easier."),
    ("How can I keep vegetables nutritious while cooking?", "Cook them briefly, avoid soaking cut vegetables for long, and use a lid on low heat. Overcooking destroys both texture and nutrients."),
    ("What can I do if a dish is too salty?", "Add a little water, some unsalted ingredients, or a piece of potato to absorb salt. Tasting as you cook prevents the problem."),
    ("How should leftover food be handled?", "Cool it, refrigerate it promptly in a covered container, and reheat it thoroughly once. Food left out for many hours should not be eaten."),
]
bank_examples("v6_general_roman", ROMAN_QA, 3)
bank_examples("v6_general_en", ENGLISH_QA, 3)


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
    # v5 ke andar ke duplicates bhi hatao (ratta nahi)
    seen=set(); uniq=[]
    for e in rows:
        k=e["messages"][-2]["content"]+"||"+e["messages"][-1]["content"]
        if k in seen: continue
        seen.add(k); uniq.append(e)
    print(name, "deduped", len(rows)-len(uniq))
    rows=uniq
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
