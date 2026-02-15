#!/usr/bin/env python3
"""
PostToolUse hook: Block verbose/decorative comment patterns.

Catches:
- Section dividers (===, ---, ***)
- "This function/method/class..." comments
- "The following code..." comments  
- Obvious inline comments ("# return result", "# loop through")
- Redundant docstrings that restate function names

Exit codes:
- 0: No violations found
- 2: Violations found, block with feedback
"""
import ast
import json
import re
import sys

# Patterns for verbose comments (pattern, description)
VERBOSE_PATTERNS = [
    # Section dividers
    (r'^#\s*[=\-*#]{4,}\s*$', "Section divider line (decorative)"),
    (r'^#\s*[=\-*#]{2,}.*[=\-*#]{2,}\s*$', "Decorated section header"),
    
    # "This X..." patterns
    (r'#\s*This\s+(function|method|class|module|variable|code|block|section)\s',
     "Comment starting with 'This function/method...'"),
    
    # "The following..." patterns
    (r'#\s*The\s+following\s+(code|function|method|block|section)\s',
     "Comment starting with 'The following...'"),
    
    # "Below/Above we..." patterns
    (r'#\s*(Below|Above)\s+(we|is|are)\s', "Comment using 'Below/Above we...'"),
    
    # Stating the obvious
    (r'#\s*(Return|Returns)\s+(the\s+)?(result|value|data)\.?\s*$',
     "Obvious comment '# Return the result'"),
    (r'#\s*(Loop|Iterate)\s+(through|over)\s+(the\s+)?(items|elements|list|array)',
     "Obvious comment about looping"),
    (r'#\s*(Check|Verify)\s+(if|whether)\s+(the\s+)?(condition|value)',
     "Obvious comment about checking condition"),
    (r'#\s*Initialize\s+(the\s+)?(variable|value|counter|list|dict)',
     "Obvious comment about initialization"),
    (r'#\s*Set\s+\w+\s+to\s+', "Obvious comment 'Set X to Y'"),
    (r'#\s*Increment\s+(the\s+)?(counter|value|index)',
     "Obvious comment about incrementing"),
    (r'#\s*Add\s+(the\s+)?\w+\s+to\s+(the\s+)?(list|array|dict)',
     "Obvious comment about adding to collection"),
    (r'#\s*Create\s+(a\s+)?(new\s+)?(instance|object)\s+of\s+',
     "Obvious comment about creating instance"),
    (r'#\s*Call\s+(the\s+)?\w+\s+(method|function)',
     "Obvious comment about calling function"),
    (r'#\s*Get\s+(the\s+)?\w+\s+from\s+(the\s+)?',
     "Obvious comment about getting value"),
    (r'#\s*(Import|Importing)\s+(the\s+)?(necessary|required)\s+',
     "Obvious comment about imports"),
    (r'#\s*(Define|Defining)\s+(a\s+)?(helper\s+)?(function|method|class)\s+',
     "Obvious comment about defining something"),
    
    # Multi-sentence comments that should be concise
    (r'#\s*\w+.*\.\s+\w+.*\.', "Multi-sentence comment - be more concise"),
]


def check_verbose_comments(content: str) -> list:
    """Check for verbose comment patterns."""
    violations = []
    lines = content.splitlines()

    for i, line in enumerate(lines, 1):
        stripped = line.strip()
        if not stripped.startswith('#'):
            continue
        
        # Skip shebang and encoding declarations
        if stripped.startswith('#!') or 'coding' in stripped.lower():
            continue
            
        for pattern, description in VERBOSE_PATTERNS:
            if re.search(pattern, stripped, re.IGNORECASE):
                violations.append(f"Line {i}: {description}")
                break  # Only report first match per line

    return violations


def check_redundant_docstrings(content: str) -> list:
    """Check for docstrings that just restate function names."""
    violations = []

    try:
        tree = ast.parse(content)
    except SyntaxError:
        return violations

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if (node.body and
                isinstance(node.body[0], ast.Expr) and
                isinstance(node.body[0].value, ast.Constant) and
                isinstance(node.body[0].value.value, str)):

                docstring = node.body[0].value.value.strip().lower()
                func_name = node.name.lower()

                # Convert function name to words
                name_words = re.sub(r'[_-]', ' ', func_name)
                
                # Check redundant patterns
                if docstring == name_words or docstring.rstrip('.') == name_words:
                    violations.append(
                        f"Line {node.body[0].lineno}: Redundant docstring "
                        f"restates '{node.name}' - add meaningful description or remove"
                    )
                elif (docstring.startswith(name_words) and 
                      len(docstring) < len(name_words) + 15):
                    violations.append(
                        f"Line {node.body[0].lineno}: Docstring just restates "
                        f"function name '{node.name}'"
                    )

    return violations


def main():
    input_data = json.load(sys.stdin)

    tool_name = input_data.get('tool_name', '')
    tool_input = input_data.get('tool_input', {})

    if tool_name not in ('Edit', 'Write'):
        sys.exit(0)

    file_path = tool_input.get('file_path', '')

    # Check Python files
    if not file_path.endswith('.py'):
        sys.exit(0)

    if tool_name == 'Write':
        content = tool_input.get('content', '')
    else:
        content = tool_input.get('new_string', '')

    if not content:
        sys.exit(0)

    violations = []
    violations.extend(check_verbose_comments(content))
    violations.extend(check_redundant_docstrings(content))

    if violations:
        error_msg = (
            "VERBOSE COMMENT VIOLATION\n"
            "Comments should be minimal and meaningful.\n\n"
            "Violations:\n"
        )
        for v in violations:
            error_msg += f"  - {v}\n"
        error_msg += (
            "\nFix: Remove decorative/obvious comments. "
            "Code should be self-documenting."
        )
        print(error_msg, file=sys.stderr)
        sys.exit(2)

    sys.exit(0)


if __name__ == '__main__':
    main()
