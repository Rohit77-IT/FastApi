import uvicorn

if __name__ == "__main__":
    # When reload=True, uvicorn needs the application as an import string.
    uvicorn.run("app.app:app", host="127.0.0.1", port=8000, reload=True)
