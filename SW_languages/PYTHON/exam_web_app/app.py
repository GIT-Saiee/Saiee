from flask import Flask, render_template, request
import mysql.connector

app = Flask(__name__)

def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",          # Replace with your MySQL username
        password="mysql123",  # Replace with your MySQL password
        database="exam_system"
    )

def fetch_exam_data(cursor):
    cursor.execute("SELECT question_id, question_text, allow_multiple FROM questions")
    questions = cursor.fetchall()

    exam = []
    for q_id, q_text, allow_multiple in questions:
        cursor.execute(
            "SELECT option_label, option_text, is_correct FROM options WHERE question_id = %s ORDER BY option_label",
            (q_id,)
        )
        options = cursor.fetchall()
        correct_answers = {opt[0].upper() for opt in options if opt[2]}

        exam.append({
            "id": q_id,
            "text": q_text,
            "allow_multiple": bool(allow_multiple),
            "options": [{"label": opt[0], "text": opt[1]} for opt in options],
            "correct_answers": correct_answers
        })
    return exam

@app.route("/", methods=["GET", "POST"])
def take_exam():
    conn = get_db_connection()
    cursor = conn.cursor()
    exam = fetch_exam_data(cursor)

    if request.method == "POST":
        student_name = request.form.get("student_name", "Anonymous").strip()

        # 1. Create attempt record
        cursor.execute(
            "INSERT INTO exam_attempts (student_name, total_questions) VALUES (%s, %s)",
            (student_name, len(exam))
        )
        attempt_id = cursor.lastrowid

        score = 0
        results_breakdown = []

        # 2. Grade each question
        for q in exam:
            # getlist() captures both single radio values and multiple checkbox values
            selected = request.form.getlist(f"question_{q['id']}")
            student_set = {ans.strip().upper() for ans in selected}

            is_correct = (student_set == q["correct_answers"])
            if is_correct:
                score += 1

            formatted_sub = ",".join(sorted(student_set)) if student_set else "None"
            formatted_ans = ",".join(sorted(q["correct_answers"]))

            # Save to student_submissions table
            cursor.execute(
                """INSERT INTO student_submissions 
                   (attempt_id, question_id, selected_labels, is_correct) 
                   VALUES (%s, %s, %s, %s)""",
                (attempt_id, q["id"], formatted_sub, is_correct)
            )

            results_breakdown.append({
                "question_text": q["text"],
                "student_answer": formatted_sub,
                "correct_answer": formatted_ans,
                "is_correct": is_correct
            })

        # 3. Update final score
        cursor.execute(
            "UPDATE exam_attempts SET score = %s WHERE attempt_id = %s",
            (score, attempt_id)
        )
        conn.commit()
        cursor.close()
        conn.close()

        percentage = round((score / len(exam)) * 100, 1) if exam else 0
        return render_template(
            "result.html",
            student_name=student_name,
            score=score,
            total=len(exam),
            percentage=percentage,
            breakdown=results_breakdown
        )

    cursor.close()
    conn.close()
    return render_template("exam.html", exam=exam)

if __name__ == "__main__":
    app.run(debug=True)
