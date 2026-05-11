#!/usr/bin/env python3
"""
QS Subject Ranking Scraper — Dynamic Browser Edition
=====================================================
Replaces the broken QS API approach with dynamic browser scraping.
QS locked down their /rankings/endpoint API — it now returns
{"result":false,"message":"no result found."} for all subjects.

This scraper uses the same dynamic browser approach as the web-scraper skill
(Scrapling with stealth mode) which bypasses Cloudflare and renders JS.

Usage:
    python3 qs_subject_dynamic.py --subject linguistics --country US --pages 5
    python3 qs_subject_dynamic.py --subject computer-science --country US --pages 5
    python3 qs_subject_dynamic.py --subject biology --country US --pages 5

Output:
    output/qs/qs_{subject}_us_rankings.json
"""

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

# Map common subject names to QS URL slugs
SUBJECT_MAP = {
    "linguistics": "linguistics",
    "computer-science": "computer-science-information-systems",
    "computer-science-information-systems": "computer-science-information-systems",
    "cs": "computer-science-information-systems",
    "biology": "biological-sciences",
    "biological-sciences": "biological-sciences",
    "zoology": "biological-sciences",
    "marine-biology": "biological-sciences",
    "neuroscience": "biological-sciences",
    "engineering": "engineering-technology",
    "engineering-technology": "engineering-technology",
    "business": "business-management-studies",
    "business-management-studies": "business-management-studies",
    "psychology": "psychology",
    "economics": "economics-econometrics",
    "economics-econometrics": "economics-econometrics",
    "mathematics": "mathematics",
    "physics": "physics-astronomy",
    "physics-astronomy": "physics-astronomy",
    "chemistry": "chemistry",
    "medicine": "medicine",
    "law": "law-legal-studies",
    "law-legal-studies": "law-legal-studies",
    "english": "english-language-literature",
    "english-language-literature": "english-language-literature",
    "history": "history",
    "philosophy": "philosophy",
    "sociology": "sociology",
    "political-science": "politics-international-studies",
    "politics-international-studies": "politics-international-studies",
    "environmental-science": "environmental-sciences",
    "environmental-sciences": "environmental-sciences",
    "geography": "geography",
    "anthropology": "anthropology",
    "communications": "communication-media-studies",
    "communication-media-studies": "communication-media-studies",
    "art-design": "art-design",
    "architecture": "architecture-built-environment",
    "architecture-built-environment": "architecture-built-environment",
    "education": "education-training",
    "education-training": "education-training",
    "data-science": "data-science-artificial-intelligence",
    "data-science-artificial-intelligence": "data-science-artificial-intelligence",
}

# US university name patterns for filtering
US_NAME_PATTERNS = [
    "University of California", "University of Michigan", "University of Texas",
    "University of Florida", "University of Washington", "University of Illinois",
    "University of Wisconsin", "University of Minnesota", "University of Colorado",
    "University of Arizona", "University of Oregon", "University of Utah",
    "University of Maryland", "University of Pittsburgh", "University of Rochester",
    "University of Southern California", "University of Miami", "University of Virginia",
    "University of Notre Dame", "University of the Pacific", "University of San Diego",
    "University of Denver", "University of Portland", "University of San Francisco",
    "University of Kansas", "University of Nebraska", "University of Iowa",
    "University of Missouri", "University of Oklahoma", "University of Arkansas",
    "University of Mississippi", "University of Alabama", "University of Georgia",
    "University of Tennessee", "University of Kentucky", "University of South Carolina",
    "University of North Carolina", "University of New York", "University of Massachusetts",
    "University of Connecticut", "University of New Hampshire", "University of Vermont",
    "University of Maine", "University of Rhode Island", "University of Delaware",
    "University of New Jersey", "University of Hawai",
    "New York University", "Boston University", "Boston College",
    "Northeastern University", "Brandeis University", "Tufts University",
    "Emory University", "Vanderbilt University", "Rice University",
    "Washington University", "Georgetown University", "Wake Forest University",
    "University of Chicago", "Northwestern University", "Johns Hopkins University",
    "Duke University", "Brown University", "Yale University", "Harvard University",
    "Princeton University", "Stanford University", "MIT", "Massachusetts Institute of Technology",
    "Columbia University", "Cornell University", "Dartmouth College",
    "University of Pennsylvania", "Carnegie Mellon University",
    "Case Western Reserve University", "Purdue University",
    "Ohio State University", "Penn State", "Indiana University",
    "Florida State University", "Texas A&M", "Arizona State University",
    "Reed College", "Swarthmore College", "Amherst College", "Williams College",
    "Pomona College", "Middlebury College", "Wellesley College",
    "Bryn Mawr College", "Smith College", "Mount Holyoke College",
    "Carleton College", "Grinnell College", "Macalester College",
    "Oberlin College", "Kenyon College", "Davidson College",
    "Wesleyan University", "Colby College", "Bates College",
    "Bowdoin College", "Hamilton College", "Colgate University",
    "University of Richmond", "Elon University", "Furman University",
    "Whitman College", "Lewis & Clark College", "Occidental College",
    "Pitzer College", "Scripps College", "Claremont McKenna College",
    "Harvey Mudd College", "Skidmore College", "Bard College",
    "Barnard College", "Binghamton University", "Stony Brook University",
    "Rutgers University", "Georgia Institute of Technology",
    "Rensselaer Polytechnic Institute", "Worcester Polytechnic Institute",
    "Illinois Institute of Technology", "Rochester Institute of Technology",
    "Michigan Technological University", "Colorado School of Mines",
    "Santa Clara University", "Loyola Marymount University", "Pepperdine University",
    "Chapman University", "University of Redlands", "Willamette University",
    "Gonzaga University", "Seattle University", "University of Puget Sound",
    "Whitworth University", "Trinity College", "Connecticut College",
    "Vassar College", "Haverford College", "Franklin & Marshall College",
    "Dickinson College", "Gettysburg College", "Lafayette College",
    "Bucknell University", "Lehigh University", "Tulane University",
    "Southern Methodist University", "Baylor University",
    "Texas Christian University", "University of Tulsa",
    "University of the South", "Rhodes College",
    "Syracuse University", "University at Buffalo",
    "Clarkson University", "Union College", "St. Lawrence University",
    "Fordham University", "St. John's University", "Pace University",
    "Hofstra University", "Adelphi University", "Iona University",
    "Marist College", "Manhattan College", "Quinnipiac University",
    "Fairfield University", "Providence College", "College of the Holy Cross",
    "Clark University", "University of New Haven", "Yale University",
    "University of Central Florida", "Florida International University",
    "University of South Florida", "University of North Florida",
    "Georgia State University", "Georgia Southern University",
    "North Carolina State University", "Clemson University",
    "College of Charleston", "Virginia Commonwealth University",
    "George Mason University", "James Madison University",
    "Old Dominion University", "University of Mary Washington",
    "Delaware State University", "Seton Hall University",
    "Stevens Institute of Technology", "New Jersey Institute of Technology",
    "Rowan University", "The College of New Jersey",
    "Montclair State University", "William Paterson University",
    "Michigan State University", "Wayne State University",
    "Western Michigan University", "Eastern Michigan University",
    "Central Michigan University", "Northern Michigan University",
    "Grand Valley State University", "Ferris State University",
    "Marquette University", "University of Iowa", "Iowa State University",
    "Illinois State University", "Southern Illinois University",
    "Northern Illinois University", "Loyola University Chicago",
    "DePaul University", "Ball State University", "Butler University",
    "Valparaiso University", "University of Evansville",
    "University of Cincinnati", "Miami University",
    "Ohio University", "Kent State University",
    "University of Toledo", "Wright State University",
    "University of Dayton", "Xavier University",
    "University of Louisville", "Western Kentucky University",
    "Eastern Kentucky University", "University of Memphis",
    "East Tennessee University", "Auburn University",
    "University of South Alabama", "University of North Alabama",
    "Mississippi State University", "University of Southern Mississippi",
    "Jackson State University", "Louisiana State University",
    "University of Louisiana", "University of New Orleans",
    "University of Arkansas", "Oklahoma State University",
    "Kansas State University", "Saint Louis University",
    "University of Houston", "University of North Texas",
    "Texas Tech University", "Northern Arizona University",
    "University of New Mexico", "New Mexico State University",
    "Colorado State University", "Brigham Young University",
    "Utah State University", "University of Nevada",
    "University of Montana", "Montana State University",
    "University of Wyoming", "University of Idaho",
    "Oregon State University", "Washington State University",
    "California State University", "University of Alaska",
    "Northern Arizona University", "University of Hawai",
]


def is_us_school(name):
    """Check if a school name indicates it's a US institution."""
    for pattern in US_NAME_PATTERNS:
        if pattern in name:
            return True
    return False


def scrape_qs_page(subject_slug, page=1):
    """Scrape a single page of QS subject rankings using dynamic browser."""
    url = f"https://www.topuniversities.com/university-subject-rankings/{subject_slug}"
    if page > 1:
        url += f"?page={page}"

    scraper_script = str(Path.home() / ".openclaw/skills/web-scraper/scripts/scrape.py")

    try:
        result = subprocess.run(
            [sys.executable, scraper_script, url, "--mode", "dynamic", "--max-text", "80000"],
            capture_output=True, text=True, timeout=90
        )
        return result.stdout + result.stderr
    except subprocess.TimeoutExpired:
        return None
    except Exception as e:
        print(f"  Error: {e}")
        return None


def extract_rankings(html_content):
    """Extract university rankings from QS dynamic page content."""
    schools = []
    lines = html_content.split('\n')

    i = 0
    while i < len(lines):
        line = lines[i].strip()
        rank_match = re.match(r'^=?(\d+)$', line)

        if rank_match:
            rank = int(rank_match.group(1))

            # Look ahead for score and school name
            if i + 2 < len(lines):
                score_line = lines[i + 1].strip()
                name_line = lines[i + 2].strip()

                if "Overall Score" in score_line:
                    score_match = re.search(r'Overall Score:\s*([\d.]+)', score_line)
                    if not score_match and i + 3 < len(lines):
                        score_text = lines[i + 2].strip()
                        score_match = re.match(r'^([\d.]+)$', score_text)
                        if score_match:
                            name_line = lines[i + 3].strip() if i + 3 < len(lines) else ""

                    school_name = name_line.strip()
                    score = float(score_match.group(1)) if score_match else None

                    if school_name and re.search(
                        r'(University|Institute|College|School|Academy|Polytechnic)',
                        school_name, re.IGNORECASE
                    ):
                        # Filter out noise
                        noise_patterns = [
                            'Rank', 'Score', 'Employ', 'Academic', 'International',
                            'Scholarship', 'Student', 'Compare', 'Shortlist', 'More Info',
                            'Sign up', 'Register', 'Filter', 'Results', 'Quick View',
                            'Table View', 'Published', 'Clear', 'Apply', 'Unlock',
                            'free', 'site membership', 'direct university', 'Register today',
                            'popup', 'improve', 'experience', 'close this', 'Already have',
                            'Linguistics', 'Communication', 'Computer Science', 'Data Science',
                            'Development', 'Engineering', 'Geophysics', 'Modern Languages',
                            'Music', 'Social Policy', 'Employability', 'Employer', 'H-index',
                            'Citations', 'Overall Score', 'In order', 'To explore',
                        ]
                        if not any(p in school_name for p in noise_patterns):
                            schools.append({
                                "name": school_name,
                                "rank": rank,
                                "score": score,
                            })
                            i += 3
                            continue
        i += 1

    return schools


def scrape_subject(subject, country="US", max_pages=5):
    """Scrape QS subject rankings for a given subject."""
    subject_slug = SUBJECT_MAP.get(subject.lower(), subject.lower())
    print(f"📊 QS Subject Rankings: {subject} (slug: {subject_slug})")
    print(f"   Country: {country}, Max pages: {max_pages}")
    print()

    all_schools = []
    seen_names = set()

    for page in range(1, max_pages + 1):
        print(f"  Page {page}...", end=" ", flush=True)
        content = scrape_qs_page(subject_slug, page)

        if not content:
            print("failed")
            break

        schools = extract_rankings(content)
        if not schools:
            print("no more schools")
            break

        new_count = 0
        for school in schools:
            name = school["name"]
            if name not in seen_names:
                seen_names.add(name)
                if country == "US" and is_us_school(name):
                    all_schools.append(school)
                    new_count += 1
                elif country != "US":
                    all_schools.append(school)
                    new_count += 1

        print(f"+{new_count} schools (total: {len(all_schools)})")

        if new_count == 0:
            break

        time.sleep(2)

    return all_schools


def main():
    parser = argparse.ArgumentParser(description="QS Subject Ranking Scraper (Dynamic)")
    parser.add_argument("--subject", required=True, help="Subject name")
    parser.add_argument("--country", default="US", help="Country filter (default: US)")
    parser.add_argument("--pages", type=int, default=5, help="Max pages (default: 5)")
    parser.add_argument("--output", default=None, help="Output JSON file")
    args = parser.parse_args()

    schools = scrape_subject(args.subject, args.country, args.pages)

    print(f"\n✅ Total: {len(schools)} schools")
    for s in schools[:30]:
        score_str = f" (Score: {s['score']})" if s['score'] else ""
        print(f"  #{s['rank']} {s['name']}{score_str}")

    # Save output
    output_dir = Path("output/qs")
    output_dir.mkdir(parents=True, exist_ok=True)

    if args.output:
        output_path = args.output
    else:
        slug = args.subject.replace("-", "_")
        output_path = str(output_dir / f"qs_{slug}_us_rankings.json")

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(schools, f, indent=2, ensure_ascii=False)
    print(f"\n💾 Saved to {output_path}")


if __name__ == "__main__":
    main()
