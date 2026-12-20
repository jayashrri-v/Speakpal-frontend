import os
import re
import random
import sqlite3
import datetime
from flask import Flask, request, jsonify, render_template, session, redirect
from werkzeug.security import generate_password_hash, check_password_hash
from ml_engine import evaluate_answer

app = Flask(__name__, static_folder="static", template_folder="templates")
app.secret_key = "speakpal_secret_key_review2_production"

DB_FILE = "speakpal.db"

def get_db_connection():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cur = conn.cursor()

    # 1. Ensure Users Table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            phone TEXT DEFAULT '',
            role TEXT DEFAULT 'Candidate',
            bio TEXT DEFAULT '',
            resume_filename TEXT DEFAULT '',
            resume_skills TEXT DEFAULT '',
            suggested_track TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Check and migrate users columns if needed
    cur.execute("PRAGMA table_info(users)")
    user_cols = [row["name"] for row in cur.fetchall()]
    if "resume_filename" not in user_cols:
        cur.execute("ALTER TABLE users ADD COLUMN resume_filename TEXT DEFAULT ''")
    if "resume_skills" not in user_cols:
        cur.execute("ALTER TABLE users ADD COLUMN resume_skills TEXT DEFAULT ''")
    if "suggested_track" not in user_cols:
        cur.execute("ALTER TABLE users ADD COLUMN suggested_track TEXT DEFAULT ''")

    # 2. Ensure Sessions Table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            category TEXT NOT NULL,
            difficulty TEXT DEFAULT 'Intermediate',
            total_questions INTEGER DEFAULT 5,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    """)

    # Check and migrate sessions table columns (Fixes total_questions error)
    cur.execute("PRAGMA table_info(sessions)")
    session_cols = [row["name"] for row in cur.fetchall()]
    if "total_questions" not in session_cols:
        cur.execute("ALTER TABLE sessions ADD COLUMN total_questions INTEGER DEFAULT 5")
    if "difficulty" not in session_cols:
        cur.execute("ALTER TABLE sessions ADD COLUMN difficulty TEXT DEFAULT 'Intermediate'")

    # 3. Ensure Answers Table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS answers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL,
            question TEXT NOT NULL,
            answer TEXT NOT NULL,
            score INTEGER DEFAULT 0,
            communication INTEGER DEFAULT 0,
            confidence INTEGER DEFAULT 0,
            clarity INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (session_id) REFERENCES sessions (id)
        )
    """)

    conn.commit()
    conn.close()

# Execute automatic initialization and migration immediately
init_db()

# Full Question Bank: 4 Categories x 3 Levels x 20 Unique Questions
MASTER_QUESTION_BANK = {
    "Technical": {
        "Beginner": [
            "What is the difference between a compiled and an interpreted programming language?",
            "Can you explain the difference between a variable and a constant in code?",
            "What is an array, and how is it indexed in memory?",
            "What are conditional statements and loops, and why are they fundamental in coding?",
            "What is a function, and why is modular programming encouraged?",
            "Explain the difference between local and global variables.",
            "What is the difference between synchronous and asynchronous code?",
            "What is an HTTP request, and what are GET and POST methods?",
            "Explain what a database table and a primary key are.",
            "What is version control, and why do developers use Git?",
            "What is the difference between a frontend and a backend system?",
            "What is an API, and what role does JSON play in data interchange?",
            "Explain what a syntax error is versus a runtime error.",
            "What is recursion in simple terms, and what is a base condition?",
            "What is a string, and how is it manipulated in programming?",
            "What is a dictionary or hash map, and how does key-value lookup work?",
            "What does IDE stand for, and why is debugging an essential developer skill?",
            "What is the purpose of comments and clean naming conventions in code?",
            "What is an exception, and why should exceptions be handled with try/catch?",
            "Explain what responsive design means in modern web development."
        ],
        "Intermediate": [
            "Explain the difference between SQL and NoSQL databases, and when you would choose each.",
            "What is the role of RESTful APIs, and what makes an HTTP method idempotent?",
            "How do you manage version control and resolve complex merge conflicts in Git?",
            "Describe Object-Oriented Programming (OOP) principles and compare inheritance with composition.",
            "Explain the difference between process and thread, and how multithreading is handled.",
            "What is a database index, and how does it optimize query performance?",
            "Explain the difference between shallow copy and deep copy in memory.",
            "What are closures in JavaScript/Python, and where are they useful?",
            "What is middleware in a web framework, and how does request/response interception work?",
            "Explain ACID properties in transactional databases.",
            "What is an ORM, and what are the trade-offs of using an ORM over raw SQL queries?",
            "How does JWT (JSON Web Token) authentication work across stateless web services?",
            "Explain Big O notation and how you analyze time and space complexity.",
            "What is the difference between synchronous execution and non-blocking asynchronous I/O?",
            "Explain CORS (Cross-Origin Resource Sharing) and how browsers enforce it.",
            "What is connection pooling, and why is it crucial for database throughput?",
            "How do hashing algorithms differ from encryption algorithms?",
            "Explain how the Document Object Model (DOM) is constructed and rendered by the browser.",
            "What is garbage collection in high-level languages, and how does memory management work?",
            "What is unit testing, and how does Test-Driven Development (TDD) improve code reliability?"
        ],
        "Advanced": [
            "How does the operating system handle virtual memory, paging, and page faults?",
            "Explain the internal mechanics of a B-Tree index versus an LSM-Tree in database engines.",
            "How would you diagnose and resolve a severe memory leak in a high-concurrency production backend?",
            "Explain how the Python GIL (Global Interpreter Lock) impacts multi-core CPU bound concurrency.",
            "Describe the internal architecture of the V8 JavaScript engine and just-in-time (JIT) compilation.",
            "What are zero-copy operations in Linux, and how do they optimize high-throughput network servers?",
            "Explain write-ahead logging (WAL) and how relational engines guarantee crash recovery.",
            "How does TCP flow control differ from TCP congestion control algorithms like BBR or Cubic?",
            "Explain lock contention, deadlocks, and strategies for lock-free data structures.",
            "What are memory barriers, cache coherency protocols, and how do CPUs handle volatile variables?",
            "Explain the mechanics of distributed consensus algorithms like Raft versus Paxos.",
            "How do database isolation levels (Read Committed, Repeatable Read, Serializable) handle phantom reads?",
            "What are the operational challenges of maintaining zero-downtime database schema migrations at scale?",
            "Explain asynchronous event loops at the kernel level using epoll, kqueue, or IOCP.",
            "How does garbage collection in modern runtimes achieve sub-millisecond pauses?",
            "What is database query plan optimization, and how do cost-based optimizers utilize column histograms?",
            "Explain thread safety and atomic instructions at the CPU assembly level (CAS - Compare-And-Swap).",
            "How do microservices implement transactional consistency using the Saga Pattern instead of two-phase commit?",
            "What are memory-mapped files (mmap) and when are they optimal for persistence engines?",
            "How would you architect a deterministic distributed rate limiter across multiple geographic regions?"
        ]
    },
    "HR": {
        "Beginner": [
            "Tell me about yourself, your educational journey, and what made you choose this field.",
            "What are your top three strengths, and how do you apply them?",
            "What is an area of improvement or weakness you are currently working on?",
            "Why are you interested in joining our company specifically?",
            "How do you prioritize your daily tasks and academic assignments?",
            "Describe a time when you had to learn a completely new topic under a short deadline.",
            "Do you prefer working independently or collaboratively as part of a team, and why?",
            "How do you handle constructive criticism or feedback from a teacher or mentor?",
            "Tell me about a project you are genuinely proud of completing.",
            "How do you stay calm and composed when exams or deadlines pile up?",
            "What motivates you to perform at your best every day?",
            "Describe a time you assisted a teammate or classmate who was struggling.",
            "What kind of work environment enables you to be most productive?",
            "Where do you see yourself developing professionally over the next two years?",
            "What does professional integrity mean to you in a workplace setting?",
            "Tell me about a time you made a minor mistake and how you rectified it.",
            "How do you manage communication when working on group deliverables?",
            "What are your hobbies or interests outside of technical studies?",
            "How do you ensure you meet commitments when unexpected interruptions arise?",
            "What questions do you typically ask an interviewer to understand company culture?"
        ],
        "Intermediate": [
            "Describe a significant disagreement you had with a team member and how you reached a solution.",
            "Tell me about a project where requirements shifted unexpectedly and how you adapted.",
            "How do you explain technical concepts or roadblocks to non-technical stakeholders?",
            "Describe a situation where you had to lead a project or take ownership of an initiative.",
            "Tell me about a time you missed a milestone or deadline. How did you manage expectations?",
            "How do you balance delivering quick results against maintaining high code quality?",
            "Describe a time you received difficult performance feedback. What actions did you take?",
            "How do you manage stress and maintain focus during high-pressure production releases?",
            "Give an example of how you mentored or onboarded a peer in a previous endeavor.",
            "Describe a time when you noticed an inefficiency in a workflow and took initiative to improve it.",
            "Tell me about a situation where you had to persuade peers to adopt your proposed technical solution.",
            "How do you handle working with a cross-functional partner who has competing priorities?",
            "Describe a time you took a calculated professional risk that either succeeded or taught you a lesson.",
            "How do you prevent burnout while sustaining high velocity in fast-paced sprint cycles?",
            "Tell me about a scenario where you disagreed with a manager’s decision. How did you proceed?",
            "Describe how you ensure inclusive and transparent communication within a distributed team.",
            "What steps do you take when you realize you do not have sufficient information to proceed?",
            "Tell me about a time you balanced multiple high-priority deliverables simultaneously.",
            "How do you handle ambiguous requirements and formulate an actionable roadmap?",
            "Where do you envision your career trajectory progressing in the next three to five years?"
        ],
        "Advanced": [
            "How do you cultivate psychological safety and engineering excellence within a team under your leadership?",
            "Describe a time you navigated an organizational restructuring or shifting strategic company priorities.",
            "How do you resolve deep philosophical divides between engineering leads on architectural direction?",
            "Tell me about a time you advocated for significant technical debt remediation to executive leadership.",
            "How do you assess, hire, and cultivate senior engineering talent while eliminating unconscious bias?",
            "Describe how you handle a scenario where a business KPI directly clashes with ethical software standards.",
            "Tell me about a high-stakes failure in production under your supervision. How did you handle executive communication?",
            "How do you design transparent performance evaluation frameworks that reward long-term business impact?",
            "Describe a time you negotiated vendor contracts, partner integrations, or cross-enterprise SLA commitments.",
            "How do you sustain strategic long-term vision while navigating short-term quarterly investor pressures?",
            "Tell me about an instance where you had to make a tough personnel termination decision with dignity and fairness.",
            "How do you align multiple independent engineering squads behind a unified technology roadmap?",
            "Describe your strategy for driving continuous innovation without compromising operational stability.",
            "How do you manage stakeholder expectations when unexpected external delays threaten a flagship launch?",
            "Tell me about a time you led a cultural turnaround in an engineering organization suffering from low morale.",
            "How do you evaluate whether to build custom in-house infrastructure versus adopting commercial third-party platforms?",
            "Describe your methodology for conducting blameless post-mortems following major production outages.",
            "How do you empower junior and mid-level contributors to exercise autonomy and make decisive technical choices?",
            "Tell me about a time you championed diversity, equity, and inclusion initiatives that yielded measurable cultural gains.",
            "What legacy do you aspire to leave in the engineering organizations and people you lead?"
        ]
    },
    "DataScience": {
        "Beginner": [
            "What is the difference between supervised, unsupervised, and reinforcement learning?",
            "What is a DataFrame in Pandas, and how do you load a CSV file into it?",
            "Explain the difference between classification and regression with simple examples.",
            "What are features and target labels in a machine learning dataset?",
            "What is the purpose of splitting data into training and testing sets?",
            "What is a confusion matrix, and what does it tell you about model performance?",
            "Explain what missing values are and two common strategies to impute them.",
            "What is the difference between mean, median, and mode, and when is median preferred?",
            "What is exploratory data analysis (EDA), and why is data visualization important?",
            "What is linear regression, and how does it find the line of best fit?",
            "What is logistic regression, and why is the sigmoid function used?",
            "What does correlation mean, and does correlation imply causation?",
            "What is standard deviation, and how does it measure data variance?",
            "Explain one-hot encoding versus label encoding for categorical variables.",
            "What is Scikit-Learn, and what is the typical fit and predict workflow?",
            "What is normalization versus standardization in feature scaling?",
            "Explain what a Decision Tree is and how it splits data at each node.",
            "What is an outlier, and how can outliers affect statistical models?",
            "What are NumPy arrays, and why are they faster than standard Python lists?",
            "What is cross-validation, and why is K-Fold validation valuable?"
        ],
        "Intermediate": [
            "Explain the trade-off between Precision and Recall. When would you prioritize Recall over Precision?",
            "What is the Bias-Variance tradeoff, and how does it relate to underfitting and overfitting?",
            "How do Random Forests reduce variance compared to an individual Decision Tree?",
            "Explain how Gradient Boosting algorithms (like XGBoost or LightGBM) optimize residuals.",
            "What are the mathematical differences between L1 (Lasso) and L2 (Ridge) regularization?",
            "How do you handle severe class imbalance in classification problems beyond simple resampling?",
            "Explain the ROC curve and AUC metric. When can high AUC be misleading?",
            "What is PCA (Principal Component Analysis), and how does it achieve dimensionality reduction?",
            "Explain the mechanics of K-Means clustering and how you determine the optimal K with the elbow method.",
            "What is data leakage in ML pipelines, and what precautions prevent it during feature engineering?",
            "Explain the differences between bagging and boosting ensemble methodologies.",
            "How do Convolutional Neural Networks (CNNs) utilize kernels and pooling to extract spatial patterns?",
            "What is the vanishing gradient problem in deep neural networks, and how do ReLU or ResNets resolve it?",
            "Explain tokenization, TF-IDF, and word embeddings (Word2Vec) in Natural Language Processing.",
            "What is hyperparameter tuning, and how does Bayesian Optimization compare to Grid Search?",
            "Explain how Recurrent Neural Networks (RNNs) and LSTMs capture temporal dependencies in sequence data.",
            "What are evaluation metrics for regression models (MSE, RMSE, MAE, R-squared) and their sensitivities?",
            "How do you evaluate feature importance in black-box models using SHAP or LIME?",
            "What are embedding spaces, and how does cosine similarity measure semantic proximity?",
            "Explain the role of activation functions in introducing non-linearity into neural architectures."
        ],
        "Advanced": [
            "Explain the mathematical mechanics of the Self-Attention mechanism in Transformer architectures.",
            "How do FlashAttention and multi-query attention (MQA) optimize GPU memory bandwidth during LLM inference?",
            "What strategies prevent catastrophic forgetting during supervised fine-tuning (SFT) or LoRA adaptation of foundation models?",
            "Explain RLHF (Reinforcement Learning from Human Feedback) versus DPO (Direct Preference Optimization).",
            "How would you design a production feature store and real-time inference pipeline handling sub-50ms latency at 10,000 QPS?",
            "Explain the difference between model drift and concept drift, and how to build automated statistical monitoring triggers.",
            "How do Vector Databases (e.g., Milvus, Pinecone) index billions of embeddings using HNSW or IVF-PQ graphs?",
            "Explain quantization techniques (GPTQ, AWQ, GGUF) and how 4-bit weight representations impact perplexity.",
            "Describe the architecture of Retrieval-Augmented Generation (RAG) with hybrid dense-sparse search and re-ranking models.",
            "What are the structural differences between encoder-only, decoder-only, and encoder-decoder Transformer topologies?",
            "How does distributed model training partition weights and activations using DeepSpeed ZeRO stages 1, 2, and 3?",
            "Explain temperature, top-p (nucleus sampling), and frequency penalties in autoregressive token generation.",
            "How would you detect and mitigate hallucination in production LLM applications using deterministic verification guardrails?",
            "Explain the mathematical differences between Adam, AdamW, and Adafactor optimizers.",
            "What are Mixture of Experts (MoE) architectures, and how do routing networks allocate tokens across sparse expert layers?",
            "Explain contrastive learning and how models like CLIP jointly project vision and text embeddings into a shared latent space.",
            "How do diffusion models mathematically reverse Gaussian noise processes during text-to-image synthesis?",
            "What are the computational bottlenecks of KV-cache growth in long-context window inference, and how are they alleviated?",
            "Explain how causal inference and do-calculus differ from standard correlational predictive modeling in decision intelligence.",
            "How would you architect a continuous automated ML retraining pipeline with shadow deployments and canary validation?"
        ]
    },
    "SystemDesign": {
        "Beginner": [
            "What is the difference between a client and a server in system architecture?",
            "Explain vertical scaling versus horizontal scaling with a practical analogy.",
            "What is a Load Balancer, and why is it essential for high-availability systems?",
            "What is caching, and how does it improve system responsiveness?",
            "What is the difference between a relational database and a key-value store?",
            "What is a Content Delivery Network (CDN), and how does it reduce geographical latency?",
            "What is DNS (Domain Name System), and what happens when you type a URL into a browser?",
            "Explain the difference between stateless and stateful service architectures.",
            "What is a reverse proxy (e.g., Nginx), and what functions does it perform?",
            "What is database replication, and what is the difference between primary and replica nodes?",
            "What is a single point of failure (SPOF), and how do engineers eliminate it?",
            "Explain bandwidth versus latency in network communications.",
            "What is an API gateway, and why is it placed in front of microservices?",
            "What is horizontal auto-scaling based on CPU or memory thresholds?",
            "Explain what server logs and health checks are in production reliability.",
            "What is a message broker in simple terms, and why do decoupled systems use queues?",
            "What is the difference between throughput and response time?",
            "What is cloud computing (IaaS vs PaaS vs SaaS) in system deployments?",
            "Why is HTTPS encrypted communication mandatory for modern web systems?",
            "What does high availability (99.9% uptime) mean in practical infrastructure terms?"
        ],
        "Intermediate": [
            "How would you design a scalable rate-limiting service for an API gateway?",
            "Explain the CAP theorem and the trade-offs between consistency and availability.",
            "What caching strategies (Cache-Aside, Write-Through, Write-Behind) do you choose for high-read workflows?",
            "How does database sharding work, and what are the challenges of cross-shard joins and rebalancing?",
            "Explain how distributed message queues like Apache Kafka guarantee message ordering and fault tolerance.",
            "What is consistent hashing, and how does it prevent mass cache invalidation during node addition/removal?",
            "How would you design a URL shortening service like Bitly with high read-to-write ratios?",
            "Explain database connection pooling and how to prevent connection exhaustion under spiky loads.",
            "How does an asynchronous worker architecture (e.g., Celery/RabbitMQ) decouple heavy tasks from API request lifecycles?",
            "Explain optimistic locking versus pessimistic locking for concurrent inventory reservations.",
            "What is the Circuit Breaker pattern in microservices, and how does it prevent cascading failures?",
            "How would you design a real-time notification service delivering push, SMS, and email alerts?",
            "Explain the trade-offs of microservices architecture versus a modular monolith.",
            "How do relational databases implement read replicas with asynchronous replication lag?",
            "What is event-driven architecture, and how does event sourcing differ from traditional CRUD state storage?",
            "How would you design a scalable polling or leaderboard system with Redis sorted sets?",
            "Explain webhooks versus long-polling versus WebSockets for persistent real-time duplex communication.",
            "What are database connection timeouts, retries with exponential backoff, and jitter?",
            "How do you design an idempotent payment processing endpoint to prevent duplicate credit card charges?",
            "Explain distributed tracing (e.g., OpenTelemetry) and how correlation IDs follow requests across microservices."
        ],
        "Advanced": [
            "How would you architect a distributed video streaming platform like YouTube or Netflix for global delivery?",
            "Explain the consensus mechanics of the Raft algorithm (Leader Election, Log Replication, Safety).",
            "How would you design a multi-region active-active database deployment handling bidirectional data conflicts?",
            "Explain how Google Spanner uses TrueTime atomic clocks to provide externally consistent distributed transactions.",
            "How would you design an end-to-end distributed search engine like Elasticsearch indexing millions of documents per second?",
            "Explain the LSM-Tree (Log-Structured Merge-Tree) architecture and compaction strategies (Leveled vs Size-Tiered).",
            "How would you design a real-time collaborative editing service like Google Docs or Figma using CRDTs or OT?",
            "Explain gossip protocols and distributed failure detection in decentralized peer-to-peer rings like Apache Cassandra.",
            "How would you architect an ultra-low-latency financial order-matching engine executing trades in microseconds?",
            "Describe the architecture of a distributed object storage system like Amazon S3 handling exabytes of blob data.",
            "How do you prevent the thundering herd problem and cache stampedes in multi-tiered caching topologies?",
            "Explain distributed deadlock detection in multi-partition transactional storage engines.",
            "How would you design a global geo-distributed ride-matching dispatch system like Uber with real-time geospatial indexing?",
            "Explain how zero-knowledge architectures protect sensitive user data across distributed third-party compute nodes.",
            "How would you design a distributed metrics and observability system processing 50 million time-series data points per minute?",
            "Explain write amplification, read amplification, and space amplification trade-offs in modern storage engines.",
            "How do you architect an enterprise disaster recovery architecture with Zero Recovery Point Objective (RPO) and near-zero RTO?",
            "Explain how BFT (Byzantine Fault Tolerance) algorithms reach consensus in adversarial untrusted networks.",
            "How would you design a large-scale real-time ad-bidding exchange operating within an immutable 100ms SLA window?",
            "Explain how service meshes (e.g., Envoy/Istio) manage mTLS encryption, traffic splitting, and telemetry at scale."
        ]
    }
}

# --- PAGE ROUTING ---
@app.route("/")
@app.route("/index.html")
def route_index():
    return render_template("index.html")

@app.route("/<page>.html")
def render_html_pages(page):
    template_file = f"{page}.html"
    if os.path.exists(os.path.join(app.template_folder, template_file)):
        return render_template(template_file)
    return redirect("/dashboard.html")

# --- AUTHENTICATION APIS ---
@app.route("/api/register", methods=["POST"])
def api_register():
    data = request.get_json() or {}
    name = data.get("name", "").strip()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not name or not email or not password:
        return jsonify({"success": False, "message": "All fields are required."}), 400

    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT id FROM users WHERE email = ?", (email,))
    if cur.fetchone():
        conn.close()
        return jsonify({"success": False, "message": "Email is already registered. Please login."}), 400

    hashed_pw = generate_password_hash(password)
    cur.execute("INSERT INTO users (name, email, password) VALUES (?, ?, ?)", (name, email, hashed_pw))
    conn.commit()
    user_id = cur.lastrowid
    conn.close()

    session["user_id"] = user_id
    session["user_name"] = name
    session["user_email"] = email
    return jsonify({"success": True, "message": "Account created successfully."})

@app.route("/api/login", methods=["POST"])
def api_login():
    data = request.get_json() or {}
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, name, email, password FROM users WHERE email = ?", (email,))
    user = cur.fetchone()
    conn.close()

    if user and check_password_hash(user["password"], password):
        session["user_id"] = user["id"]
        session["user_name"] = user["name"]
        session["user_email"] = user["email"]
        return jsonify({"success": True, "message": "Signed in successfully."})

    return jsonify({"success": False, "message": "Invalid email or password."}), 401

@app.route("/logout")
@app.route("/api/logout")
def logout():
    session.clear()
    return redirect("/login.html")

# --- RESUME INTELLIGENCE & TRACK RECOMMENDATION API ---
@app.route("/api/analyze-resume", methods=["POST"])
def api_analyze_resume():
    try:
        user_id = session.get("user_id")
        data = request.get_json() or {}
        filename = data.get("filename", "resume.pdf")
        text_content = str(data.get("text_content", "")).lower()

        tech_keywords = ["python", "java", "c++", "c#", "javascript", "react", "html", "css", "node", "express", "sql", "git", "rest", "backend", "frontend", "fullstack", "oop"]
        ds_keywords = ["machine learning", "deep learning", "data science", "pandas", "numpy", "tensorflow", "pytorch", "nlp", "ai", "model", "regression", "classification", "scikit", "statistics", "analytics"]
        sys_keywords = ["scalability", "distributed", "microservices", "docker", "kubernetes", "aws", "cloud", "kafka", "redis", "load balancer", "caching", "database design", "architecture", "system design"]
        hr_keywords = ["leadership", "management", "communication", "team lead", "presentation", "public speaking", "collaboration", "agile", "scrum", "mentoring", "negotiation", "conflict resolution"]

        tech_matches = [w for w in tech_keywords if w in text_content]
        ds_matches = [w for w in ds_keywords if w in text_content]
        sys_matches = [w for w in sys_keywords if w in text_content]
        hr_matches = [w for w in hr_keywords if w in text_content]

        scores = {
            "DataScience": len(ds_matches) * 2.2,
            "SystemDesign": len(sys_matches) * 2.1,
            "Technical": len(tech_matches) * 1.5,
            "HR": len(hr_matches) * 1.8
        }

        suggested_track = "Technical"
        if any(scores.values()):
            suggested_track = max(scores, key=scores.get)

        descriptions = {
            "Technical": "Based on your programming experience, software projects, and algorithmic competencies, SpeakPal recommends practicing **Technical Software Engineering Interviews** to sharpen your core development and data structure discussions.",
            "DataScience": "Your resume highlights strong capabilities in machine learning, statistical modeling, and data manipulation pipelines. We recommend the **Data Science & AI track** to test your modeling, evaluation, and algorithmic intuition.",
            "SystemDesign": "Your background demonstrates familiarity with architectural design, distributed cloud systems, and scalable services. SpeakPal suggests practicing the **System Design track** to test large-scale trade-offs and latency optimization.",
            "HR": "Your resume showcases strong team collaboration, leadership roles, and project ownership. We suggest starting with **HR & Behavioral Practice** to refine your articulation of conflict resolution, career milestones, and workplace scenarios."
        }

        all_skills = list(set(tech_matches + ds_matches + sys_matches + hr_matches))
        if not all_skills:
            all_skills = ["Software Development", "Problem Solving", "Team Collaboration"]

        if user_id:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("""
                UPDATE users
                SET resume_filename = ?, resume_skills = ?, suggested_track = ?
                WHERE id = ?
            """, (filename, ", ".join(all_skills[:12]), suggested_track, user_id))
            conn.commit()
            conn.close()

        return jsonify({
            "success": True,
            "filename": filename,
            "suggested_track": suggested_track,
            "description": descriptions[suggested_track],
            "detected_skills": all_skills[:10],
            "score_breakdown": {
                "Technical": len(tech_matches),
                "Data Science": len(ds_matches),
                "System Design": len(sys_matches),
                "Behavioral/HR": len(hr_matches)
            }
        })
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500

# --- USER PROFILE & STATS APIS ---
@app.route("/api/user-stats")
def api_user_stats():
    user_id = session.get("user_id")
    user_name = session.get("user_name", "Candidate")

    if not user_id:
        return jsonify({
            "name": user_name,
            "interviews_count": 0,
            "avg_score": 0,
            "questions_count": 0,
            "communication": 0,
            "confidence": 0,
            "clarity": 0,
            "history": []
        })

    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, category, created_at FROM sessions WHERE user_id = ? ORDER BY id DESC", (user_id,))
    sessions = cur.fetchall()
    session_ids = [s["id"] for s in sessions]

    if not session_ids:
        conn.close()
        return jsonify({
            "name": user_name,
            "interviews_count": 0,
            "avg_score": 0,
            "questions_count": 0,
            "communication": 0,
            "confidence": 0,
            "clarity": 0,
            "history": []
        })

    placeholders = ",".join("?" * len(session_ids))
    cur.execute(f"""
        SELECT 
            COUNT(*) as total_answers,
            AVG(score) as avg_score,
            AVG(communication) as avg_comm,
            AVG(confidence) as avg_conf,
            AVG(clarity) as avg_clar
        FROM answers 
        WHERE session_id IN ({placeholders})
    """, session_ids)
    stats = cur.fetchone()

    cur.execute(f"""
        SELECT sessions.category, sessions.created_at, AVG(answers.score) as session_score, COUNT(answers.id) as q_count
        FROM sessions
        JOIN answers ON sessions.id = answers.session_id
        WHERE sessions.user_id = ?
        GROUP BY sessions.id
        ORDER BY sessions.id DESC
        LIMIT 5
    """, (user_id,))
    history_rows = cur.fetchall()
    conn.close()

    history = []
    for h in history_rows:
        history.append({
            "category": h["category"],
            "date": h["created_at"][:10] if h["created_at"] else "Recently",
            "score": round(h["session_score"] or 0),
            "questions": h["q_count"]
        })

    return jsonify({
        "name": user_name,
        "interviews_count": len(sessions),
        "avg_score": round(stats["avg_score"] or 0),
        "questions_count": stats["total_answers"] or 0,
        "communication": round(stats["avg_comm"] or 0),
        "confidence": round(stats["avg_conf"] or 0),
        "clarity": round(stats["avg_clar"] or 0),
        "history": history
    })

@app.route("/api/user-profile", methods=["GET", "POST"])
def api_user_profile():
    user_id = session.get("user_id")

    if not user_id:
        return jsonify({
            "name": session.get("user_name", "Candidate"),
            "email": session.get("user_email", ""),
            "phone": "",
            "role": "Candidate",
            "bio": "Preparing for mock interviews.",
            "resume_filename": "",
            "resume_skills": "",
            "suggested_track": "",
            "interviews_count": 0,
            "avg_score": 0,
            "questions_count": 0
        })

    conn = get_db_connection()
    cur = conn.cursor()

    if request.method == "POST":
        data = request.get_json() or {}
        new_name = data.get("name", "").strip()
        new_phone = data.get("phone", "").strip()
        new_role = data.get("role", "").strip()
        new_bio = data.get("bio", "").strip()

        if new_name:
            session["user_name"] = new_name
            try:
                cur.execute("""
                    UPDATE users 
                    SET name = ?, phone = ?, role = ?, bio = ?
                    WHERE id = ?
                """, (new_name, new_phone, new_role, new_bio, user_id))
                conn.commit()
            except Exception:
                pass
        conn.close()
        return jsonify({"success": True, "message": "Profile updated."})

    cur.execute("SELECT name, email, phone, role, bio, resume_filename, resume_skills, suggested_track FROM users WHERE id = ?", (user_id,))
    user = cur.fetchone()

    cur.execute("SELECT id FROM sessions WHERE user_id = ?", (user_id,))
    sessions = cur.fetchall()
    session_ids = [s["id"] for s in sessions]

    interviews_count = len(session_ids)
    avg_score = 0
    questions_count = 0

    if session_ids:
        placeholders = ",".join("?" * len(session_ids))
        cur.execute(f"SELECT COUNT(*) as q_cnt, AVG(score) as avg_sc FROM answers WHERE session_id IN ({placeholders})", session_ids)
        row = cur.fetchone()
        if row:
            questions_count = row["q_cnt"] or 0
            avg_score = round(row["avg_sc"] or 0)

    conn.close()

    return jsonify({
        "name": user["name"] if user else session.get("user_name", "Candidate"),
        "email": user["email"] if user else session.get("user_email", ""),
        "phone": user["phone"] if user and user["phone"] else "",
        "role": user["role"] if user and user["role"] else "Software Engineer Candidate",
        "bio": user["bio"] if user and user["bio"] else "Preparing for upcoming technical and behavioral interviews.",
        "resume_filename": user["resume_filename"] if user and user["resume_filename"] else "",
        "resume_skills": user["resume_skills"] if user and user["resume_skills"] else "",
        "suggested_track": user["suggested_track"] if user and user["suggested_track"] else "",
        "interviews_count": interviews_count,
        "avg_score": avg_score,
        "questions_count": questions_count
    })

# --- DYNAMIC QUESTION SELECTION & PRACTICE SESSION APIS ---
@app.route("/api/start-session", methods=["POST"])
def api_start_session():
    data = request.get_json() or {}
    category = data.get("category", "Technical")
    difficulty = data.get("difficulty", "Intermediate")
    count_requested = int(data.get("question_count", 5))
    user_id = session.get("user_id", 1)

    if count_requested not in [5, 10, 15, 20]:
        count_requested = 5

    category_pool = MASTER_QUESTION_BANK.get(category, MASTER_QUESTION_BANK["Technical"])
    difficulty_pool = category_pool.get(difficulty, category_pool["Intermediate"])

    selected_questions = random.sample(difficulty_pool, min(count_requested, len(difficulty_pool)))

    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO sessions (user_id, category, difficulty, total_questions, created_at) VALUES (?, ?, ?, ?, ?)",
        (user_id, category, difficulty, count_requested, datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    )
    conn.commit()
    session_id = cur.lastrowid
    conn.close()

    return jsonify({
        "success": True,
        "session_id": session_id,
        "category": category,
        "difficulty": difficulty,
        "question_count": count_requested,
        "questions": selected_questions
    })

@app.route("/api/submit-answer", methods=["POST"])
def api_submit_answer():
    data = request.get_json() or {}
    session_id = data.get("session_id")
    question = data.get("question", "")
    answer = data.get("answer", "")
    category = data.get("category", "Technical")
    is_skipped = data.get("is_skipped", False)

    if is_skipped:
        metrics = {
            "overall": 20,
            "communication": 25,
            "confidence": 35,
            "clarity": 30,
            "feedback": "Topic skipped. Review foundational concepts and terminology for this area."
        }
    else:
        metrics = evaluate_answer(question, answer, category)

    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO answers (session_id, question, answer, score, communication, confidence, clarity)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        session_id,
        question,
        answer,
        metrics["overall"],
        metrics["communication"],
        metrics["confidence"],
        metrics["clarity"]
    ))
    conn.commit()
    conn.close()

    return jsonify({"success": True, "metrics": metrics})

@app.route("/api/user-progress")
def api_user_progress():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({
            "has_data": False,
            "session_count": 0,
            "overall_avg": 0,
            "improvement_pct": 0,
            "communication": 0,
            "confidence": 0,
            "clarity": 0,
            "chart_points": []
        })

    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT s.id, s.category, s.created_at, 
               AVG(a.score) as session_score,
               AVG(a.communication) as comm,
               AVG(a.confidence) as conf,
               AVG(a.clarity) as clar
        FROM sessions s
        JOIN answers a ON s.id = a.session_id
        WHERE s.user_id = ?
        GROUP BY s.id
        ORDER BY s.id ASC
    """, (user_id,))
    rows = cur.fetchall()
    conn.close()

    if not rows:
        return jsonify({
            "has_data": False,
            "session_count": 0,
            "overall_avg": 0,
            "improvement_pct": 0,
            "communication": 0,
            "confidence": 0,
            "clarity": 0,
            "chart_points": []
        })

    session_scores = [round(r["session_score"] or 0) for r in rows]
    total_sessions = len(session_scores)
    overall_avg = round(sum(session_scores) / total_sessions)
    improvement_pct = session_scores[-1] - session_scores[0] if total_sessions > 1 else 0

    chart_points = []
    for idx, r in enumerate(rows[-5:]):
        chart_points.append({
            "session_num": f"S{idx + 1}",
            "score": round(r["session_score"] or 0),
            "date": r["created_at"][:10] if r["created_at"] else f"Day {idx+1}"
        })

    return jsonify({
        "has_data": True,
        "session_count": total_sessions,
        "overall_avg": overall_avg,
        "improvement_pct": improvement_pct,
        "communication": round(sum(r["comm"] or 0 for r in rows) / total_sessions),
        "confidence": round(sum(r["conf"] or 0 for r in rows) / total_sessions),
        "clarity": round(sum(r["clar"] or 0 for r in rows) / total_sessions),
        "chart_points": chart_points
    })

@app.route("/api/user-history")
def api_user_history():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"success": True, "history": []})

    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT 
            s.id,
            s.category,
            s.created_at,
            COUNT(a.id) as total_questions,
            ROUND(AVG(a.score)) as avg_score
        FROM sessions s
        LEFT JOIN answers a ON s.id = a.session_id
        WHERE s.user_id = ?
        GROUP BY s.id
        ORDER BY s.id DESC
    """, (user_id,))
    rows = cur.fetchall()
    conn.close()

    history = []
    category_icons = {"Technical": "💻", "HR": "👤", "DataScience": "📊", "SystemDesign": "🏗️"}
    for r in rows:
        q_cnt = r["total_questions"] or 0
        if q_cnt == 0:
            continue
        history.append({
            "session_id": r["id"],
            "category": r["category"],
            "icon": category_icons.get(r["category"], "🎯"),
            "date": r["created_at"][:16] if r["created_at"] else "Recently",
            "questions": q_cnt,
            "score": int(r["avg_score"] or 0)
        })

    return jsonify({"success": True, "history": history})

if __name__ == "__main__":
    app.run(debug=True, port=5000)