import sys
from pathlib import Path

if Path(sys.executable).stem == "OCRClient":
    from scriptum_studio.ai_ocr import main

    main()
elif sys.argv[1:] == ["--self-test"]:
    import os, tempfile, traceback

    with tempfile.TemporaryDirectory() as isolated:
        os.environ["SCRIPTUM_STUDIO_HOME"] = isolated
        from scriptum_studio.diagnostics import check

        try:
            check()
        except BaseException:
            Path("diagnostic-error.log").write_text(
                traceback.format_exc(), encoding="utf8"
            )
            raise SystemExit(1)
else:
    from scriptum_studio.studio import main

    main()
