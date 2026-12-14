# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

block_cipher = None
root = Path(SPECPATH).resolve().parent
frontend_dist = root / 'frontend' / 'dist'

datas = []
if frontend_dist.exists():
    datas.append((str(frontend_dist), 'static'))

a = Analysis(
    ['run.py'],
    pathex=[str(Path(SPECPATH).resolve())],
    binaries=[],
    datas=datas,
    hiddenimports=[
        'app.main', 'app.core.config', 'app.core.runtime_config', 'app.core.events',
        'app.db.models', 'app.db.session', 'app.db.seed',
        'app.agent.graph', 'app.agent.state', 'app.agent.prompts',
        'app.api.routes_calls', 'app.api.routes_twilio', 'app.api.routes_events', 'app.api.routes_sim', 'app.api.routes_setup', 'app.api.routes_webcall',
        'app.services.call_session', 'app.services.stt', 'app.services.tts', 'app.services.redis_store',
        'app.integrations.twilio_voice', 'app.tools.business', 'app.rag.store',
        'aiosqlite', 'asyncpg', 'pgvector', 'multipart', 'httpx', 'websockets',
        'langgraph', 'langchain_core', 'langchain_openai', 'openai',
        'twilio', 'deepgram', 'elevenlabs', 'redis', 'sqlalchemy.dialects.sqlite',
        'audioop', 'audioop._audioop',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='callflow-ai',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
