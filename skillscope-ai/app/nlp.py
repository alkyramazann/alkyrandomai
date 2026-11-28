"""Dictionary-based skill extraction + title normalisation (explainable, no black box)."""
import re
SK = {"Python":["python"],"R":["R"],"SQL":["sql"],"Java":["java"],"JavaScript":["javascript","js"],"TypeScript":["typescript"],
"C++":["c++"],"C#":["c#"],"Go":["Go","golang"],"Scala":["scala"],"Pandas":["pandas"],"NumPy":["numpy"],
"Scikit-learn":["scikit-learn","sklearn","scikit learn"],"TensorFlow":["tensorflow"],"PyTorch":["pytorch"],
"Spark":["spark","pyspark"],"Hadoop":["hadoop"],"Kafka":["kafka"],"Airflow":["airflow"],"dbt":["dbt"],"Snowflake":["snowflake"],
"BigQuery":["bigquery"],"Redshift":["redshift"],"Databricks":["databricks"],"AWS":["aws","amazon web services"],"Azure":["azure"],
"GCP":["gcp","google cloud"],"Docker":["docker"],"Kubernetes":["kubernetes","k8s"],"Terraform":["terraform"],"Git":["git","github"],
"Linux":["linux"],"Power BI":["power bi","powerbi"],"Tableau":["tableau"],"Excel":["excel"],"Looker":["looker"],
"Machine Learning":["machine learning"],"Deep Learning":["deep learning"],"NLP":["nlp","natural language processing"],
"Computer Vision":["computer vision"],"LLMs":["llm","llms","large language model","large language models"],
"Statistics":["statistics","statistical"],"A/B Testing":["a/b testing","a/b test"],"ETL":["etl"],
"Data Modeling":["data modeling","data modelling"],"React":["react","reactjs"],"Node.js":["node.js","nodejs"],
"FastAPI":["fastapi"],"Django":["django"],"Flask":["flask"],"PostgreSQL":["postgresql","postgres"],"MySQL":["mysql"],"MongoDB":["mongodb"]}
_CS = {"R", "Go"}  # ambiguous: match case-sensitively
_PAT = {}
for name, al in SK.items():
    cs = [re.escape(a) for a in al if a in _CS]; ci = [re.escape(a) for a in al if a not in _CS]
    parts = []
    if ci: parts.append(re.compile(r"(?<![\w+#.])(?:%s)(?![\w+#])" % "|".join(ci), re.I))
    if cs: parts.append(re.compile(r"(?<![\w+#.])(?:%s)(?![\w+#])" % "|".join(cs)))
    _PAT[name] = parts
CANON = {k.lower(): k for k in SK}
def extract_skills(text):
    text = text or ""
    return sorted(n for n, ps in _PAT.items() if any(p.search(text) for p in ps))
_RULES = [(r"machine learning|\bml\b|\bai\b","Machine Learning Engineer"),(r"data engineer|etl developer","Data Engineer"),
(r"data scien","Data Scientist"),(r"analytics engineer","Analytics Engineer"),(r"business intelligence|\bbi\b","BI Developer"),
(r"data analy|business analy","Data Analyst"),(r"software|developer|programmer","Software Engineer")]
_SEN = r"\b(senior|sr|junior|jr|lead|principal|staff|intern|internship|associate|i{1,3})\b"
def normalize_title(t):
    t = re.sub(r"[^\w\s/+#-]", " ", str(t).lower())
    for pat, canon in _RULES:
        if re.search(pat, t): return canon
    return re.sub(r"\s+", " ", re.sub(_SEN, " ", t)).strip().title() or "Unknown"
