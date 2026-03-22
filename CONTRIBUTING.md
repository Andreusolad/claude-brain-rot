# Contribuir a Claude Brain Rot

## Reportar un bug

Abre un issue con:
- Sistema operativo y version
- Version de Python (`python --version`)
- Output completo del script cuando ocurre el error
- Contenido de tu `.env` (sin las credenciales, obviamente)

## Proponer una feature

Abre un issue antes de hacer un PR. Asi evitamos trabajo duplicado
y podemos discutir si encaja con el proyecto.

## Reglas de seguridad del codigo

Hay secciones del codigo marcadas con comentarios `SEGURIDAD:` que
no deben modificarse sin cuidado:

- **Deteccion de red**: la logica de `is_claude_actively_working()` y
  `find_claude_processes()` es critica. No cambiar sin entender el impacto.
- **Maquina de estados**: los estados `WAITING/MONITORING/BROWSER_OPEN` y
  sus transiciones tienen histeresis intencionada.
- **Manejo de senales**: `SIGINT/SIGTERM` garantizan cierre limpio.
- **Credenciales**: siempre desde `.env` via `python-dotenv`. Nunca hardcodeadas.

Si necesitas tocar algo de esto, actualiza los comentarios de seguridad
correspondientes en el codigo.

## Como hacer un PR

1. Crea un branch desde `main`
2. Haz tus cambios con una descripcion clara
3. Verifica que `install.sh` / `install.bat` siguen funcionando
4. No rompas la compatibilidad con Windows, macOS y Linux
5. Abre el PR con una descripcion de que cambia y por que
