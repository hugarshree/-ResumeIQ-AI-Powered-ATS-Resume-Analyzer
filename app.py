import os
import json
import re
from flask import Flask, render_template, request, jsonify
import urllib.request
import urllib.error

app = Flask(__name__)

SKILLS_TO_CHECK = [
    "Python", "Java", "SQL", "HTML", "CSS", "JavaScript",
    "Flask", "Docker", "AWS", "Git"
]

ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")


def call_claude(prompt: str) -> dict:
    """Call Anthropic Claude API and return parsed JSON."""
    if not ANTHROPIC_API_KEY:
        return mock_analysis(prompt)

    payload = json.dumps({
        "model": "claude-sonnet-4-20250514",
        "max_tokens": 1000,
        "messages": [{"role": "user", "content": prompt}]
    }).encode("utf-8")

    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "x-api-key": ANTHROPIC_API_KEY,
            "anthropic-version": "2023-06-01",
        },
        method="POST"
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            text = data["content"][0]["text"]
            clean = re.sub(r"```(?:json)?|```", "", text).strip()
            return json.loads(clean)
    except Exception as e:
        return mock_analysis(prompt, error=str(e))


def mock_analysis(prompt: str, error: str = "") -> dict:
    """Fallback mock analysis when API key is not set."""
    resume_text = prompt[prompt.find("RESUME:"):].lower() if "RESUME:" in prompt else prompt.lower()
    found = [s for s in SKILLS_TO_CHECK if s.lower() in resume_text]
    missing = [s for s in SKILLS_TO_CHECK if s.lower() not in resume_text]
    score = max(20, min(95, int((len(found) / len(SKILLS_TO_CHECK)) * 100)))

    return {
        "ats_score": score,
        "found_skills": found,
        "missing_skills": missing,
        "suggestions": [
            "Add a clear summary section at the top highlighting your key strengths.",
            "Use specific metrics and numbers to quantify your achievements (e.g., 'improved performance by 40%').",
            "Tailor your resume keywords to match the job description more precisely.",
            "Include relevant certifications and links to portfolio/GitHub projects.",
            "Organize experience with consistent formatting: Role · Company · Dates · Bullet points.",
            f"Consider adding these in-demand skills: {', '.join(missing[:3]) if missing else 'all checked skills found'}."
        ],
        "summary": f"Resume analyzed with {len(found)}/{len(SKILLS_TO_CHECK)} key skills detected. "
                   + ("Set ANTHROPIC_API_KEY for AI-powered analysis." if error or not ANTHROPIC_API_KEY else "")
    }


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/analyze", methods=["POST"])
def analyze():
    data = request.get_json()
    resume_text = (data or {}).get("resume", "").strip()

    if not resume_text:
        return jsonify({"error": "Resume text is required."}), 400

    prompt = f"""Analyze this resume for ATS compatibility. Return ONLY valid JSON with no markdown.

RESUME:
{resume_text}

Skills to check (case-insensitive): {', '.join(SKILLS_TO_CHECK)}

Return this exact JSON structure:
{{
  "ats_score": <integer 0-100>,
  "found_skills": [<list of skills found in resume>],
  "missing_skills": [<list of skills NOT found in resume>],
  "suggestions": [<5-7 specific, actionable improvement suggestions as strings>],
  "summary": "<2-3 sentence overall assessment>"
}}"""

    result = call_claude(prompt)
    return jsonify(result)


if __name__ == "__main__":
    app.run(debug=True, port=5000)
