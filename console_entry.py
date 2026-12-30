"""Console companion for the standalone GUI. It runs inside the extracted bundle."""

import sys

import login
import session

if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--login" and sys.argv[2] in ("en", "zh"):
        sys.exit(login.sign_in(sys.argv[2]))
    sys.exit(session.main())
