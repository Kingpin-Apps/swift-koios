run:
    swift run

build:
    swift build
    
clean:
    swift package clean

test:
    swift test

release:
    swift build -c release

# Point ledger numbers in the vendored spec at exact types, inline deep $refs, fix nullable anyOfs (idempotent)
exact-numbers:
    python3 scripts/exact-numbers.py

# Update changelog
changelog:
	cz ch
    
# Bump version according to changelog
bump: changelog
	cz bump
