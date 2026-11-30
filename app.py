
import csv
import io
import sqlite3

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    make_response
)

app = Flask(__name__)
app.secret_key = "socialsync_secret_key"

DATABASE = "socialsync.db"


# ==========================================
# DATABASE CONNECTION
# ==========================================

def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


# ==========================================
# INITIALIZE DATABASE
# ==========================================

def init_db():
    conn = get_db_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT DEFAULT '',
            platform TEXT DEFAULT '',
            content_type TEXT DEFAULT '',
            caption TEXT DEFAULT '',
            hashtags TEXT DEFAULT '',
            scheduled_date TEXT DEFAULT '',
            scheduled_time TEXT DEFAULT '',
            status TEXT DEFAULT 'Scheduled'
        )
    """)

    existing_columns = [
        row["name"]
        for row in conn.execute("PRAGMA table_info(posts)").fetchall()
    ]

    required_columns = {
        "title": "TEXT DEFAULT ''",
        "platform": "TEXT DEFAULT ''",
        "content_type": "TEXT DEFAULT ''",
        "caption": "TEXT DEFAULT ''",
        "hashtags": "TEXT DEFAULT ''",
        "scheduled_date": "TEXT DEFAULT ''",
        "scheduled_time": "TEXT DEFAULT ''",
        "status": "TEXT DEFAULT 'Scheduled'"
    }

    for column, definition in required_columns.items():
        if column not in existing_columns:
            conn.execute(
                f"ALTER TABLE posts ADD COLUMN {column} {definition}"
            )

    conn.commit()
    conn.close()


# ==========================================
# DASHBOARD
# ==========================================

@app.route("/")
def home():
    conn = get_db_connection()

    total_posts = conn.execute(
        "SELECT COUNT(*) FROM posts"
    ).fetchone()[0]

    scheduled_posts = conn.execute(
        "SELECT COUNT(*) FROM posts WHERE status='Scheduled'"
    ).fetchone()[0]

    published_posts = conn.execute(
        "SELECT COUNT(*) FROM posts WHERE status='Published'"
    ).fetchone()[0]

    draft_posts = conn.execute(
        "SELECT COUNT(*) FROM posts WHERE status='Draft'"
    ).fetchone()[0]

    instagram_posts = conn.execute(
        "SELECT COUNT(*) FROM posts WHERE LOWER(platform)='instagram'"
    ).fetchone()[0]

    facebook_posts = conn.execute(
        "SELECT COUNT(*) FROM posts WHERE LOWER(platform)='facebook'"
    ).fetchone()[0]

    recent_posts = conn.execute("""
        SELECT *
        FROM posts
        ORDER BY id DESC
        LIMIT 5
    """).fetchall()

    conn.close()

    return render_template(
        "index.html",
        total_posts=total_posts,
        scheduled_posts=scheduled_posts,
        published_posts=published_posts,
        draft_posts=draft_posts,
        instagram_posts=instagram_posts,
        facebook_posts=facebook_posts,
        recent_posts=recent_posts
    )


# ==========================================
# MY POSTS
# ==========================================

@app.route("/my-posts")
def my_posts():
    search_query = request.args.get(
        "search",
        request.args.get("search_query", "")
    ).strip()

    conn = get_db_connection()

    if search_query:
        search_value = "%" + search_query + "%"

        posts = conn.execute("""
            SELECT *
            FROM posts
            WHERE title LIKE ?
               OR platform LIKE ?
               OR content_type LIKE ?
               OR caption LIKE ?
            ORDER BY id DESC
        """, (
            search_value,
            search_value,
            search_value,
            search_value
        )).fetchall()

    else:
        posts = conn.execute("""
            SELECT *
            FROM posts
            ORDER BY id DESC
        """).fetchall()

    conn.close()

    return render_template(
        "my_posts.html",
        posts=posts,
        search_query=search_query
    )


# ==========================================
# CREATE POST
# ==========================================

@app.route("/create-post", methods=["GET", "POST"])
def create_post():

    if request.method == "POST":

        title = request.form.get("title", "").strip()
        platform = request.form.get("platform", "").strip()
        content_type = request.form.get("content_type", "").strip()
        caption = request.form.get("caption", "").strip()
        hashtags = request.form.get("hashtags", "").strip()
        scheduled_date = request.form.get("scheduled_date", "").strip()
        scheduled_time = request.form.get("scheduled_time", "").strip()

        status = request.form.get("status", "Scheduled").strip()

        if status not in ["Scheduled", "Published", "Draft"]:
            status = "Scheduled"

        if not title:
            flash("Please enter a post title.", "error")
            return redirect(url_for("create_post"))

        conn = get_db_connection()

        conn.execute("""
            INSERT INTO posts (
                title, platform, content_type, caption,
                hashtags, scheduled_date, scheduled_time, status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            title, platform, content_type, caption,
            hashtags, scheduled_date, scheduled_time, status
        ))

        conn.commit()
        conn.close()

        flash("Post created successfully!", "success")
        return redirect(url_for("my_posts"))

    return render_template("create_post.html")


# ==========================================
# EDIT POST
# ==========================================

@app.route("/edit-post/<int:post_id>", methods=["GET", "POST"])
def edit_post(post_id):

    conn = get_db_connection()

    post = conn.execute(
        "SELECT * FROM posts WHERE id=?",
        (post_id,)
    ).fetchone()

    if post is None:
        conn.close()
        flash("Post not found.", "error")
        return redirect(url_for("my_posts"))

    if request.method == "POST":

        title = request.form.get("title", "").strip()
        platform = request.form.get("platform", "").strip()
        content_type = request.form.get("content_type", "").strip()
        caption = request.form.get("caption", "").strip()
        hashtags = request.form.get("hashtags", "").strip()
        scheduled_date = request.form.get("scheduled_date", "").strip()
        scheduled_time = request.form.get("scheduled_time", "").strip()

        status = request.form.get("status", "Scheduled").strip()

        if status not in ["Scheduled", "Published", "Draft"]:
            status = "Scheduled"

        if not title:
            conn.close()
            flash("Please enter a post title.", "error")
            return redirect(url_for("edit_post", post_id=post_id))

        conn.execute("""
            UPDATE posts
            SET title=?,
                platform=?,
                content_type=?,
                caption=?,
                hashtags=?,
                scheduled_date=?,
                scheduled_time=?,
                status=?
            WHERE id=?
        """, (
            title, platform, content_type, caption,
            hashtags, scheduled_date, scheduled_time, status, post_id
        ))

        conn.commit()
        conn.close()

        flash("Post updated successfully!", "success")
        return redirect(url_for("my_posts"))

    conn.close()

    return render_template("edit_post.html", post=post)


# ==========================================
# DELETE POST
# ==========================================

@app.route("/delete-post/<int:post_id>", methods=["POST"])
def delete_post(post_id):

    conn = get_db_connection()

    conn.execute(
        "DELETE FROM posts WHERE id=?",
        (post_id,)
    )

    conn.commit()
    conn.close()

    flash("Post deleted successfully!", "success")
    return redirect(url_for("my_posts"))


# ==========================================
# UPDATE STATUS
# ==========================================

@app.route("/update-status/<int:post_id>", methods=["POST"])
def update_status(post_id):

    status = request.form.get("status", "").strip()

    if status not in ["Scheduled", "Published", "Draft"]:
        flash("Invalid post status.", "error")
        return redirect(url_for("my_posts"))

    conn = get_db_connection()

    conn.execute(
        "UPDATE posts SET status=? WHERE id=?",
        (status, post_id)
    )

    conn.commit()
    conn.close()

    flash("Post status updated successfully!", "success")
    return redirect(url_for("my_posts"))


# ==========================================
# AI GENERATOR
# ==========================================

@app.route("/ai-generator", methods=["GET", "POST"])
def ai_generator():

    if request.method == "POST":
        return generate_caption()

    return render_template("ai_generator.html")


# ==========================================
# GENERATE CAPTION
# ==========================================

@app.route("/generate-caption", methods=["GET", "POST"])
def generate_caption():

    if request.method == "GET":
        return redirect(url_for("ai_generator"))

    topic = request.form.get("topic", "").strip()
    platform = request.form.get("platform", "Instagram").strip()
    content_type = request.form.get("content_type", "Post").strip()

    if not topic:
        flash("Please enter a topic.", "error")
        return redirect(url_for("ai_generator"))

    generated_caption = (
        f"Discover something amazing about {topic}! "
        "Stay connected and follow us for more updates."
    )

    generated_hashtags = (
        f"#{topic.replace(' ', '')} #SocialMedia #SocialSync #Trending"
    )

    return render_template(
        "ai_generator.html",
        generated_caption=generated_caption,
        generated_hashtags=generated_hashtags,
        topic=topic,
        platform=platform,
        content_type=content_type
    )


# ==========================================
# SAVE AI POST
# ==========================================

@app.route("/save-ai-post", methods=["GET", "POST"])
def save_ai_post():

    if request.method == "GET":
        return redirect(url_for("ai_generator"))

    title = request.form.get("title", "AI Generated Post").strip()
    platform = request.form.get("platform", "Instagram").strip()
    content_type = request.form.get("content_type", "Post").strip()
    caption = request.form.get("caption", "").strip()
    hashtags = request.form.get("hashtags", "").strip()
    scheduled_date = request.form.get("scheduled_date", "").strip()
    scheduled_time = request.form.get("scheduled_time", "").strip()

    if not caption:
        flash("Please enter a caption before saving.", "error")
        return redirect(url_for("ai_generator"))

    conn = get_db_connection()

    conn.execute("""
        INSERT INTO posts (
            title, platform, content_type, caption,
            hashtags, scheduled_date, scheduled_time, status
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        title, platform, content_type, caption,
        hashtags, scheduled_date, scheduled_time, "Draft"
    ))

    conn.commit()
    conn.close()

    flash("AI post saved successfully!", "success")
    return redirect(url_for("my_posts"))


# ==========================================
# CONTENT CALENDAR
# ==========================================

@app.route("/calendar", methods=["GET"])
def content_calendar():

    conn = get_db_connection()

    posts = conn.execute("""
        SELECT *
        FROM posts
        ORDER BY scheduled_date ASC, scheduled_time ASC
    """).fetchall()

    conn.close()

    # Convert SQLite Row objects into dictionaries for JSON
    posts = [dict(post) for post in posts]

    return render_template(
        "calendar.html",
        posts=posts
    )


# ==========================================
# ANALYTICS
# ==========================================


@app.route("/analytics")
def analytics():
    conn = get_db_connection()

    total_posts = conn.execute(
        "SELECT COUNT(*) FROM posts"
    ).fetchone()[0]

    scheduled_posts = conn.execute(
        "SELECT COUNT(*) FROM posts WHERE status = 'Scheduled'"
    ).fetchone()[0]

    published_posts = conn.execute(
        "SELECT COUNT(*) FROM posts WHERE status = 'Published'"
    ).fetchone()[0]

    draft_posts = conn.execute(
        "SELECT COUNT(*) FROM posts WHERE status = 'Draft'"
    ).fetchone()[0]

    instagram_posts = conn.execute(
        "SELECT COUNT(*) FROM posts WHERE LOWER(platform) = 'instagram'"
    ).fetchone()[0]

    facebook_posts = conn.execute(
        "SELECT COUNT(*) FROM posts WHERE LOWER(platform) = 'facebook'"
    ).fetchone()[0]

    twitter_posts = conn.execute(
        "SELECT COUNT(*) FROM posts WHERE LOWER(platform) = 'twitter'"
    ).fetchone()[0]

    linkedin_posts = conn.execute(
        "SELECT COUNT(*) FROM posts WHERE LOWER(platform) = 'linkedin'"
    ).fetchone()[0]

    recent_posts = conn.execute("""
        SELECT *
        FROM posts
        ORDER BY id DESC
        LIMIT 10
    """).fetchall()

    conn.close()

    return render_template(
        "analytics.html",
        total_posts=total_posts,
        scheduled_posts=scheduled_posts,
        published_posts=published_posts,
        draft_posts=draft_posts,
        instagram_posts=instagram_posts,
        facebook_posts=facebook_posts,
        twitter_posts=twitter_posts,
        linkedin_posts=linkedin_posts,
        recent_posts=recent_posts
    )

# ==========================================
# EXPORT CSV
# ==========================================

@app.route("/export-posts", methods=["GET"])
def export_posts():

    conn = get_db_connection()

    posts = conn.execute("""
        SELECT *
        FROM posts
        ORDER BY id DESC
    """).fetchall()

    conn.close()

    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow([
        "ID", "Title", "Platform", "Content Type",
        "Caption", "Hashtags", "Scheduled Date",
        "Scheduled Time", "Status"
    ])

    for post in posts:
        writer.writerow([
            post["id"],
            post["title"],
            post["platform"],
            post["content_type"],
            post["caption"],
            post["hashtags"],
            post["scheduled_date"],
            post["scheduled_time"],
            post["status"]
        ])

    response = make_response(output.getvalue())

    response.headers["Content-Disposition"] = (
        "attachment; filename=socialsync_posts.csv"
    )
    response.headers["Content-Type"] = "text/csv; charset=utf-8"

    return response


# ==========================================
# SETTINGS
# ==========================================

@app.route("/settings", methods=["GET"])
def settings():
    return render_template("settings.html")


# ==========================================
# RUN APPLICATION
# ==========================================

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
