# FastApi

Simple social app built with:

- **FastAPI** backend (JWT auth via fastapi-users)
- **SQLite** database
- **ImageKit** for media storage (optional)
- **Streamlit** frontend

## 1) Setup

Create a virtual environment and install dependencies:

```bash
pip install -r requirements.txt
```

### ImageKit (optional)

Copy `.env.example` to `.env` and fill in values:

```bash
copy .env.example .env
```

Environment variables used:

- `IMAGEKIT_PRIVATE_KEY`
- `IMAGEKIT_PUBLIC_KEY`
- `IMAGEKIT_URL_ENDPOINT`
- `JWT_SECRET` (required)

(`.env` should **not** be committed)

### JWT secret (required)

This project uses JWT authentication. Set a strong `JWT_SECRET` in your local `.env`.

Example:

```bash
JWT_SECRET=change-this-to-a-long-random-string
```

## 2) Run backend

From the project root:

```bash
python main.py
```

Backend will be available at: http://127.0.0.1:8000

> Note: You **do not** need to run the backend to commit/push code to GitHub.
> You only need to run it when you want to use the API / frontend locally.

## 3) Run Streamlit frontend

In a **second terminal**:

```bash
streamlit run .\app\frontend.py
```

Frontend will be available at: http://127.0.0.1:8501

Make sure the backend is running before starting the Streamlit frontend.

## Notes

- The SQLite database file (`test.db`) is created locally and is ignored by git.
- Uploaded files in `uploads/` are also ignored by git.
