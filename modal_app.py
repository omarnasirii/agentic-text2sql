import modal

image = modal.Image.debian_slim(python_version="3.11").pip_install_from_requirements("requirements.txt")

app = modal.App("agentic-text2sql", image=image)

secrets = [modal.Secret.from_name("text2sql-secrets")]  # AZURE_SQL_CONNECTION_STRING, VLLM_ENDPOINT, etc.

volume = modal.Volume.from_name("text2sql-qdrant-data", create_if_missing=True)

@app.function(
    secrets=secrets,
    volumes={"/data": volume},
    timeout=3600,
    scaledown_window=300,
)
@modal.asgi_app()
def fastapi_app():
    from api.main import app as fastapi_app
    return fastapi_app

@app.function(
    secrets=secrets,
    volumes={"/data": volume},
    timeout=3600,
)
@modal.web_server(8501)
def streamlit_app():
    import subprocess
    import os
    os.chdir("/app")
    subprocess.Popen(["streamlit", "run", "streamlit/app.py", "--server.port=8501", "--server.address=0.0.0.0"])

@app.function(
    secrets=secrets,
    schedule=modal.Cron("0 3 * * *"),
    timeout=3600,
)
def nightly_eval():
    import subprocess
    result = subprocess.run(
        ["python", "eval/run_eval.py", "--golden-set", "eval/golden_set.json"],
        capture_output=True, text=True, cwd="/app"
    )
    if result.returncode != 0:
        print(f"Eval failed: {result.stderr}")
    else:
        print("Nightly eval passed")