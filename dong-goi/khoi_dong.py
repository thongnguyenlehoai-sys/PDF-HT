import os, sys
if getattr(sys, "frozen", False):
    os.environ.setdefault("QT_LOGGING_RULES", "qt.qpa.*=false")
from pdfht.main import main
sys.exit(main())
