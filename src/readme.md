# Compilar la página

Desde la base del repositorio:

```bash
pip install -r src/requirements.txt
python src/build.py  # genera build/
```

El ensayo está en la base del repositorio (`index.md`, `ensayo.json`). `build.py` lo convierte en HTML con pandoc; la plantilla, el estilo y las interacciones están en `pagina/`. GitHub Actions publica `build/` en la rama `gh-pages`.
