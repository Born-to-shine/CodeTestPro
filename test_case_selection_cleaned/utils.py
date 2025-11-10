import ast
import tokenize
from io import StringIO
import json
import textwrap
from transformers import RobertaTokenizer
import matplotlib.pyplot as plt
import seaborn as sns
from collections import defaultdict
import os
from collections import defaultdict
from clang import cindex
import re
import torch
from transformers import RobertaTokenizer, RobertaModel
import faiss
import pickle
import numpy as np
from typing import List, Dict, Any

MAX_TOKENS = 512
index = cindex.Index.create()

tokenizer = RobertaTokenizer.from_pretrained("microsoft/unixcoder-base")

########################################################################################
# Clean Python file

def get_direct_files(root_dir, extensions):
    file_list = []
    for file in os.listdir(root_dir):
        full_path = os.path.join(root_dir, file)
        if os.path.isfile(full_path) and any(file.endswith(ext) for ext in extensions):
            file_list.append(full_path)
    return file_list

def clean_legacy_python_file(input_path):
    """
    Cleans a legacy Python file by:
    - Normalizing indentation (tabs to 4 spaces)
    - Removing trailing whitespace
    - Removing extra blank lines
    - Ensuring newline at end of file

    Args:
        input_path (str): Path to original legacy .py file
        output_path (str): Path to write cleaned file
    """
    with open(input_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    cleaned_lines = []
    for line in lines:
        # Normalize indentation: convert tabs to 4 spaces
        cleaned = line.rstrip().replace('\t', '    ')
        # Skip consecutive blank lines
        if cleaned == '' and (not cleaned_lines or cleaned_lines[-1] == ''):
            continue
        cleaned_lines.append(cleaned)

    # Ensure file ends with a newline
    if cleaned_lines and cleaned_lines[-1] != '':
        cleaned_lines.append('')

    # Write cleaned code to new file
    # with open(output_path, 'w', encoding='utf-8') as f:
    #     f.write('\n'.join(cleaned_lines))

    # print(f"✅ Cleaned file written to: {output_path}")
    return '\n'.join(cleaned_lines)

########################################################################################
# Preprocess Python file

class LegacyPythonExtractor(ast.NodeVisitor):
    def __init__(self, code, filename):
        self.filename = filename
        self.code_lines = code.splitlines()
        self.comments_map = self.extract_comments(code)
        self.functions = []

    def extract_comments(self, code):
        """Extract all comments and map them by line number."""
        comments = {}
        tokens = tokenize.generate_tokens(StringIO(code).readline)
        for toknum, tokval, start, _, _ in tokens:
            if toknum == tokenize.COMMENT:
                lineno = start[0]
                comments.setdefault(lineno, []).append(tokval.strip())
        return comments

    def collect_leading_comments(self, lineno):
        """Collect consecutive comments above a node."""
        collected = []
        i = lineno - 1
        while i > 0 and i in self.comments_map:
            collected = self.comments_map[i] + collected
            i -= 1
        return collected

    def collect_internal_comments(self, node):
        """Collect comments inside a node block."""
        comment_lines = []
        for i in range(node.lineno + 1, node.end_lineno + 1):
            if i in self.comments_map:
                comment_lines.extend(self.comments_map[i])
        return comment_lines

    def get_source_segment(self, node):
        return "\n".join(self.code_lines[node.lineno - 1:node.end_lineno])

    def visit_FunctionDef(self, node):
        parent = getattr(node, 'parent', None)
        class_name = parent.name if isinstance(parent, ast.ClassDef) else None

        docstring = ast.get_docstring(node)
        decorators = [ast.unparse(d) for d in node.decorator_list]
        leading_comments = self.collect_leading_comments(node.lineno)
        internal_comments = self.collect_internal_comments(node)

        func_source = self.get_source_segment(node)
        func_name = node.name
        filename = os.path.basename(self.filename)
        function_id = f"{os.path.basename(self.filename)}::{class_name}::{func_name}" if class_name else f"{os.path.basename(self.filename)}::null::{func_name}"

        result = {
            "function_id": function_id,
            "file_name": filename,
            "function_name": func_name,
            "class": class_name,
            "decorators": decorators,
            "docstring": docstring,
            "comments": leading_comments + internal_comments,
            "code": func_source
        }

        self.functions.append(result)

    def visit_ClassDef(self, node):
        for child in node.body:
            child.parent = node
            self.visit(child)

def add_parents(tree):
    """Annotate all AST nodes with their parent."""
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            child.parent = node

def extract_python_functions_to_json(code, file_path):
    # with open(file_path, 'r', encoding='utf-8') as f:
    #     code = f.read()

    try:
        tree = ast.parse(code)
        add_parents(tree)

        extractor = LegacyPythonExtractor(code, file_path)
        extractor.visit(tree)
        
        return extractor.functions
    except SyntaxError as e:
        lineno = e.lineno
        # print(f"AST parse error in {file_path}")
        # print(f"Error at line {lineno}: {code.splitlines()[lineno-1]}")
        return
        

    # if output_json_path:
    #     with open(output_json_path, "w", encoding="utf-8") as out:
    #         json.dump(extractor.functions, out, indent=2)
    return ''

########################################################################################
# Git diff extraction and Preprocess C file

def extract_function_by_name(code_lines, function_name):
    func_start = None
    func_pattern = re.compile(rf'\b{re.escape(function_name)}\s*\(')
    for i, line in enumerate(code_lines):
        if func_pattern.search(line):
            func_start = i
            break

    if func_start is None:
        return None

    brace_count = 0
    function_lines = []
    found_open_brace = False

    for line in code_lines[func_start:]:
        function_lines.append(line)
        brace_count += line.count('{')
        brace_count -= line.count('}')
        if '{' in line:
            found_open_brace = True
        if found_open_brace and brace_count == 0:
            break

    return "\n".join(function_lines)

def parse_diff_for_functions(diff_text):
    file_functions = {}
    current_file = None

    for line in diff_text.splitlines():
        if line.startswith("diff --git"):
            match = re.search(r"\+\+\+ b/(.*)", diff_text)
            if match:
                current_file = match.group(1)
                file_functions[current_file] = set()
        elif line.startswith("@@") and current_file:
            match = re.search(r"@@.*@@\s*(\w+)", line)
            if match:
                file_functions[current_file].add(match.group(1))

    return file_functions

def extract_function_cursor(tu, target_func):
    for cursor in tu.cursor.get_children():
        if cursor.kind == cindex.CursorKind.FUNCTION_DECL and cursor.spelling == target_func:
            return cursor
    return None

def extract_all_function_cursors(tu):
    function_cursors = []
    for cursor in tu.cursor.get_children():
        if cursor.kind == cindex.CursorKind.FUNCTION_DECL:
            function_cursors.append(cursor)
    return function_cursors

def extract_code_from_extent(extent):
    start, end = extent.start, extent.end
    with open(start.file.name, 'r', encoding='utf-8') as f:
        all_lines = f.readlines()
    function_lines = all_lines[start.line - 1:end.line]
    return all_lines, function_lines, start.line

def extract_docstring_above(all_lines, start_line):
    doc_lines = []
    idx = start_line - 2  # line above function (0-based)
    in_multiline_comment = False

    while idx >= 0:
        line = all_lines[idx].rstrip()

        # End of multiline comment
        if '*/' in line:
            in_multiline_comment = True
            doc_lines.insert(0, line)
            idx -= 1
            continue

        # Start of multiline comment
        if in_multiline_comment:
            doc_lines.insert(0, line)
            if '/*' in line:
                break
            idx -= 1
            continue

        # Single line comment
        if line.strip().startswith("//"):
            doc_lines.insert(0, line)
            idx -= 1
            continue

        # Empty line: skip
        if line.strip() == "":
            idx -= 1
            continue

        # Non-comment line: stop
        break

    return "\n".join(doc_lines).strip()

def extract_inline_comments(code_lines):
    inline = []
    in_multiline = False
    for line in code_lines:
        stripped = line.strip()
        if '//' in stripped:
            inline.append(stripped[stripped.index('//'):])
        elif '/*' in stripped:
            in_multiline = True
            inline.append(stripped[stripped.index('/*'):])
        elif in_multiline:
            inline.append(stripped)
            if '*/' in stripped:
                in_multiline = False
    return "\n".join(inline)

# def count_tokens(text):
#     return len(re.findall(r'\b\w+\b', text))  # simple word token count

def extract_c_function_with_comments(file_path, target_func):
    # tu = index.parse(file_path, args=['-E', '-Iinclude'])  # adjust includes

    base = r"E:\M.Tech\Dissertation\Project\Codebase\cpython"  # adjust as needed

    args = [
        '-DPy_BUILD_CORE_MODULE',
        '-DPyAPI_FUNC(x)=x',
        '-I' + os.path.join(base, 'Include'),
        '-I' + os.path.join(base, 'Include', 'internal'),
        '-I' + os.path.join(base, 'Objects'),
        '-I' + os.path.join(base, 'Python'),
        '-I' + os.path.join(base, 'PC'),  # for Windows builds
        '-I' + base,
        '-std=c11'
    ]

    tu = index.parse(file_path, args=args)

    if not tu:
        raise RuntimeError("Translation unit could not be parsed.")

    func_cursor = extract_function_cursor(tu, target_func)
    if not func_cursor:
        print(f"Function '{target_func}' not found.")
        return None

    all_lines, code_lines, start_line = extract_code_from_extent(func_cursor.extent)
    full_code = ''.join(code_lines)
    docstring = extract_docstring_above(all_lines, start_line)  # <-- keep this line

    inline_comments = extract_inline_comments(code_lines)

    all_comments = docstring + "\n" + inline_comments
    token_count = count_tokens(full_code + "\n" + all_comments)
    function_id = f"{os.path.basename(file_path)}::{target_func}"

    return {
        "function_id": function_id,
        "file_path": os.path.basename(file_path),
        "function_name": target_func,
        "docstring": docstring.strip(),
        "inline_comments": inline_comments.strip(),
        "code": full_code.strip(),
        "token_count": token_count
    }

def extract_all_c_functions_with_comments(file_path):
    tu = index.parse(file_path, args=['-E', '-Iinclude'])  # adjust include paths if needed
    function_items = []

    for func_cursor in extract_all_function_cursors(tu):
        target_func = func_cursor.spelling
        all_lines, code_lines, start_line = extract_code_from_extent(func_cursor.extent)
        full_code = ''.join(code_lines)

        docstring = extract_docstring_above(all_lines, start_line)
        inline_comments = extract_inline_comments(code_lines)

        all_comments = docstring + "\n" + inline_comments
        token_count = count_tokens(full_code + "\n" + all_comments)
        function_id = f"{os.path.basename(file_path)}::{target_func}"

        item = {
            "function_id": function_id,
            "file_path": os.path.basename(file_path),
            "function_name": target_func,
            "docstring": docstring.strip(),
            "inline_comments": inline_comments.strip(),
            "code": full_code.strip(),
            "token_count": token_count
        }

        function_items.append(item)

    return function_items 

def build_call_graph_and_find_parents(c_file_path, target_function_name):
    """
    Parses a C file, builds the call graph, and returns all parent functions
    (callers) of the given target function.

    Args:
        c_file_path (str): Path to the .c source file
        target_function_name (str): Function name to find callers of

    Returns:
        set: Set of parent (caller) function names
    """
    # Setup libclang index
    index = cindex.Index.create()

    # Construct clang args: adjust include paths for CPython layout
    clang_args = [
        '-DPy_BUILD_CORE',
        f'-I{os.path.dirname(c_file_path)}',
        f'-I{os.path.join(os.path.dirname(c_file_path), "..", "Include")}',
        f'-I{os.path.join(os.path.dirname(c_file_path), "..", "Include", "internal")}'
    ]

    # Parse the translation unit
    tu = index.parse(c_file_path, args=clang_args)
    if not tu:
        raise RuntimeError("TranslationUnit could not be created")

    # Build call graph
    call_graph = defaultdict(set)

    def walk_ast(node, current_func=None):
        if node.kind == cindex.CursorKind.FUNCTION_DECL:
            current_func = node.spelling
        elif node.kind == cindex.CursorKind.CALL_EXPR and current_func:
            called = node.spelling or node.displayname
            if called:
                call_graph[called].add(current_func)
        for child in node.get_children():
            walk_ast(child, current_func)

    walk_ast(tu.cursor)

    return call_graph.get(target_function_name, set())

def build_call_graph_and_find_children(c_file_path, target_function_name):
    """
    Parses a C file, builds the call graph, and returns all child functions
    (callees) called by the given target function.

    Args:
        c_file_path (str): Path to the .c source file
        target_function_name (str): Function name to find callees of

    Returns:
        set: Set of child (callee) function names
    """
    index = cindex.Index.create()

    clang_args = [
        '-DPy_BUILD_CORE',
        f'-I{os.path.dirname(c_file_path)}',
        f'-I{os.path.join(os.path.dirname(c_file_path), "..", "Include")}',
        f'-I{os.path.join(os.path.dirname(c_file_path), "..", "Include", "internal")}'
    ]

    tu = index.parse(c_file_path, args=clang_args)
    if not tu:
        raise RuntimeError("TranslationUnit could not be created")

    # Build call graph: caller -> set of callees
    call_graph = defaultdict(set)

    def walk_ast(node, current_func=None):
        if node.kind == cindex.CursorKind.FUNCTION_DECL:
            current_func = node.spelling

        elif node.kind == cindex.CursorKind.CALL_EXPR and current_func:
            # Use the referenced cursor to get callee name robustly
            referenced = node.referenced
            if referenced and referenced.kind == cindex.CursorKind.FUNCTION_DECL:
                callee_name = referenced.spelling
            else:
                # fallback if referenced is None
                callee_name = node.spelling or node.displayname

            if callee_name:
                call_graph[current_func].add(callee_name)

        for child in node.get_children():
            walk_ast(child, current_func)

    walk_ast(tu.cursor)

    return call_graph.get(target_function_name, set())

def find_child_functions(c_file_path, target_function_name):
    """
    Parses a C file and finds all child (callee) functions called
    inside the target function.

    Args:
        c_file_path (str): Path to the C source file
        target_function_name (str): Name of the function to analyze

    Returns:
        set: Set of callee function names called by target function
    """
    index = cindex.Index.create()

    clang_args = [
        '-DPy_BUILD_CORE',
        f'-I{os.path.dirname(c_file_path)}',
        f'-I{os.path.join(os.path.dirname(c_file_path), "..", "Include")}',
        f'-I{os.path.join(os.path.dirname(c_file_path), "..", "Include", "internal")}'
    ]

    tu = index.parse(c_file_path, args=clang_args)
    if not tu:
        raise RuntimeError("TranslationUnit could not be created")

    child_functions = set()

    def find_target_function(node):
        # Find the function declaration node for the target function
        if node.kind == cindex.CursorKind.FUNCTION_DECL and node.spelling == target_function_name:
            return node
        for child in node.get_children():
            found = find_target_function(child)
            if found:
                return found
        return None

    def collect_calls(node):
        if node.kind == cindex.CursorKind.CALL_EXPR:
            called_func = node.spelling or node.displayname
            if called_func:
                child_functions.add(called_func)
        for child in node.get_children():
            collect_calls(child)

    # First, locate the target function node
    target_node = find_target_function(tu.cursor)
    if target_node:
        collect_calls(target_node)
    else:
        raise ValueError(f"Function '{target_function_name}' not found in file: {c_file_path}")

    return child_functions

def convert_c_function_to_embedding_format(item):
    content_parts = []

    # Header
    content_parts.append(f"<file>: {item['function_id']}")

    # Docstring
    doc = (item.get("docstring") or "").strip()
    content_parts.append(f"<docstring>:\n{doc}")
    
    comments = (item.get("inline_comments") or "").strip()
    content_parts.append(f"<comments>:\n{comments}")

    code = item.get("code", "").strip()
    content_parts.append(f"<code>:\n{code}")

    # Join everything together
    full_content = "\n\n".join(content_parts)

    token_count = count_tokens(full_content)

    # Final dict
    return {
        "function_id": item["function_id"],
        "content": full_content,
        "tokens": token_count
    }

def convert_c_function_to_embedding_format_without_tags(item):
    content_parts = []

    # Docstring
    doc = (item.get("docstring") or "").strip()
    content_parts.append(doc)
    
    comments = (item.get("inline_comments") or "").strip()
    content_parts.append(comments)

    code = item.get("code", "").strip()
    content_parts.append(code)

    # Join everything together
    full_content = "\n\n".join(content_parts)

    token_count = count_tokens(full_content)

    # Final dict
    return {
        "function_id": item["function_id"],
        "content": full_content,
        "tokens": token_count
    }

def extract_code_segments(node, source_lines, segments):
    if not node or not node.location.file:  # Skip invalid nodes
        return
    start = node.extent.start.line - 1
    end = node.extent.end.line

    if node.kind in (
        cindex.CursorKind.IF_STMT,
        cindex.CursorKind.FOR_STMT,
        cindex.CursorKind.WHILE_STMT,
        cindex.CursorKind.SWITCH_STMT,
        cindex.CursorKind.CASE_STMT,
        cindex.CursorKind.DEFAULT_STMT,
        cindex.CursorKind.COMPOUND_STMT,
        cindex.CursorKind.RETURN_STMT,
        cindex.CursorKind.CALL_EXPR,
        cindex.CursorKind.DECL_STMT,
    ):
        segment = "\n".join(source_lines[start:end])
        segments.append((start, end, segment))

    for child in node.get_children():
        extract_code_segments(child, source_lines, segments)

def find_function_node(tu, func_name):
    for node in tu.cursor.walk_preorder():
        if node.kind == cindex.CursorKind.FUNCTION_DECL and node.spelling == func_name:
            return node
    return None

def split_c_function_by_ast(code: str, metadata: Dict[str, Any], max_tokens: int = 512) -> List[Dict[str, Any]]:
    temp_path = "__temp__.c"
    with open(temp_path, "w", encoding="utf-8") as f:
        f.write(code)

    index = cindex.Index.create()
    tu = index.parse(temp_path, args=["-xc"])
    os.remove(temp_path)

    source_lines = code.splitlines()
    func_node = find_function_node(tu, metadata["function_name"])
    # if not func_node:
    #     raise ValueError(f"Function '{metadata['function_name']}' not found.")

    segments = []
    extract_code_segments(func_node, source_lines, segments)

    # Prepare header
    header = (
        f"<file>: {metadata['function_id']}\n\n"
        f"<docstring>:\n{metadata.get('docstring', '')}\n\n"
        f"<comments>:\n{metadata.get('inline_comments', '')}\n\n"
        f"<code>:\n"
    )
    header_tokens = count_tokens(header)
    include_header = header_tokens <= max_tokens
    header_prefix = header if include_header else ""
    base_tokens = header_tokens if include_header else 0

    # Build token-aware chunks
    chunks = []
    current_chunk = ""
    current_tokens = base_tokens
    chunk_index = 1

    for _, _, segment in segments:
        segment_tokens = count_tokens(segment)
        if current_tokens + segment_tokens > max_tokens:
            chunks.append({
                "function_id": f"{metadata['function_id']}::{chunk_index}",
                "filename": metadata["file_path"],
                "function_name": metadata["function_name"],
                "tokens": current_tokens,
                "split": True,
                "content": header_prefix + current_chunk.strip()
            })
            chunk_index += 1
            current_chunk = segment + "\n"
            current_tokens = base_tokens + segment_tokens
        else:
            current_chunk += segment + "\n"
            current_tokens += segment_tokens

    if current_chunk.strip():
        chunks.append({
            "function_id": f"{metadata['function_id']}::{chunk_index if chunk_index > 1 else ''}".rstrip(":"),
            "filename": metadata["file_path"],
            "function_name": metadata["function_name"],
            "tokens": current_tokens,
            "split": chunk_index > 1,
            "content": header_prefix + current_chunk.strip()
        })

    return chunks

########################################################################################
# Create final preprocessed text for python test case embeddings - also includes splitting of tokens

def count_tokens(text):
    return len(tokenizer.tokenize(text))

def prepare_base_text(item):
    return {
        "header": f"<file>: {item['function_id']}",
        "decorators": "<decorators>:\n" + "\n".join(item.get("decorators", [])),
        "docstring": "<docstring>:\n" + (item.get("docstring") or ''),
        # "comments": "<comments>:\n" + "\n".join(item.get("comments", [])),
    }

def semantic_token_split(code, base_token_count):
    dedented_code = textwrap.dedent(code)
    try:
        module = ast.parse(dedented_code)
    except SyntaxError as e:
        # print("Syntax error while parsing: ", e)
        return [code]

    func_node = next((node for node in module.body if isinstance(node, ast.FunctionDef)), None)
    if not func_node:
        return [code]

    chunks = []
    current_chunk = []
    current_tokens = base_token_count

    for stmt in func_node.body:
        if isinstance(stmt, ast.Try):
            # Split try block
            try_segments = stmt.body
            except_segments = []
            for handler in stmt.handlers:
                except_segments.extend(handler.body)
            finally_segments = stmt.finalbody if stmt.finalbody else []

            all_try_parts = [
                ("try", try_segments),
                ("except", except_segments),
                ("finally", finally_segments)
            ]

            for label, part in all_try_parts:
                for sub_stmt in part:
                    segment = ast.get_source_segment(dedented_code, sub_stmt)
                    if not segment:
                        continue
                    segment_tokens = count_tokens(segment)
                    if current_tokens + segment_tokens > MAX_TOKENS:
                        if current_chunk:
                            chunks.append(textwrap.indent("\n".join(current_chunk), '    '))
                        current_chunk = [segment]
                        current_tokens = base_token_count + segment_tokens
                    else:
                        current_chunk.append(segment)
                        current_tokens += segment_tokens
        else:
            # print("in normal block")
            segment = ast.get_source_segment(dedented_code, stmt)
            if not segment:
                continue
            segment_tokens = count_tokens(segment)
            if current_tokens + segment_tokens > MAX_TOKENS:
                if current_chunk:
                    chunks.append(textwrap.indent("\n".join(current_chunk), '    '))
                current_chunk = [segment]
                current_tokens = base_token_count + segment_tokens
            else:
                current_chunk.append(segment)
                current_tokens += segment_tokens

    if current_chunk:
        chunks.append(textwrap.indent("\n".join(current_chunk), '    '))

    return chunks


def generate_embedding_chunks(item):
    base_parts = prepare_base_text(item)
    code = item.get("code", "")
    
    base_text = (
        f"{base_parts['header']}\n\n{base_parts['decorators']}\n\n"
        f"{base_parts['docstring']}\n\n<code>:\n"
    )
    base_token_count = count_tokens(base_text)
    function_name = item.get("function_name")
    filename = item.get("function_id").split("::")[0]

    full_text = base_text + code
    full_token_count = count_tokens(full_text)

    results = []

    if full_token_count <= MAX_TOKENS:
        results.append({
            "function_id": f"{filename}::{function_name}",
            "filename": filename,
            "function_name": function_name,
            "tokens": full_token_count,
            "split": False,
            "content": full_text.strip()
        })
    else:
        # Split semantically by AST-based statements, respecting token budget
        code_chunks = semantic_token_split(code, base_token_count)
        for idx, chunk in enumerate(code_chunks, start=1):
            content = base_text + chunk
            token_count = count_tokens(content)
            results.append({
                "function_id": f"{filename}::{function_name}::{idx}",
                "filename": filename,
                "function_name": function_name,
                "tokens": token_count,
                "split": True,
                "content": content.strip()
            })
    return results

def process_json_to_structured_json(input_path):
    with open(input_path, "r", encoding="utf-8") as f:
        functions = json.load(f)

    final_results = []
    for item in functions:
        final_results.extend(generate_embedding_chunks(item))

    return final_results

def prepare_base_text_without_tags(item):
    return {
        "decorators": "\n".join(item.get("decorators", [])),
        "docstring": (item.get("docstring") or '')
    }

def generate_embedding_chunks_without_tags(item):
    base_parts = prepare_base_text_without_tags(item)
    code = item.get("code", "")
    
    base_text = (
        f"{base_parts['decorators']}\n\n"
        f"{base_parts['docstring']}\n\n"
    )
    base_token_count = count_tokens(base_text)
    function_name = item.get("function_name")
    filename = item.get("function_id").split("::")[0]

    full_text = base_text + code
    full_token_count = count_tokens(full_text)

    results = []

    if full_token_count <= MAX_TOKENS:
        results.append({
            "function_id": f"{filename}::{function_name}",
            "filename": filename,
            "function_name": function_name,
            "tokens": full_token_count,
            "split": False,
            "content": full_text.strip()
        })
    else:
        # Split semantically by AST-based statements, respecting token budget
        code_chunks = semantic_token_split(code, base_token_count)
        for idx, chunk in enumerate(code_chunks, start=1):
            content = base_text + chunk
            token_count = count_tokens(content)
            results.append({
                "function_id": f"{filename}::{function_name}::{idx}",
                "filename": filename,
                "function_name": function_name,
                "tokens": token_count,
                "split": True,
                "content": content.strip()
            })
    return results

def process_json_to_structured_json_without_tags(input_path):
    with open(input_path, "r", encoding="utf-8") as f:
        functions = json.load(f)

    final_results = []
    for item in functions:
        final_results.extend(generate_embedding_chunks_without_tags(item))

    return final_results


########################################################################################
# EDA

def plot_token_distribution_histogram(data):

    token_counts = [entry["tokens"] for entry in data]

    plt.figure(figsize=(10, 6))
    bins = range(0, max(token_counts) + 50, 500)
    ax = sns.histplot(token_counts, bins=bins, kde=False, color="skyblue", edgecolor="black")

    # Draw the 512-token limit line
    plt.axvline(MAX_TOKENS, color='red', linestyle='--', label='512-token limit')

    # Add bar labels
    for patch in ax.patches:
        height = patch.get_height()
        if height > 0:
            ax.text(patch.get_x() + patch.get_width() / 2, height + 1,
                    f"{int(height)}", ha="center", va="bottom", fontsize=8)

    plt.title("📊 Token Count Distribution per Chunk", fontsize=14)
    plt.xlabel("Token Count", fontsize=12)
    plt.ylabel("Number of Chunks", fontsize=12)
    plt.grid(True, linestyle="--", alpha=0.5)
    plt.tight_layout()
    plt.show()


def plot_chunk_count_per_file(data):

    chunk_counts = defaultdict(int)
    for entry in data:
        chunk_counts[entry["filename"]] += 1

    # Sort and take top 15
    sorted_counts = sorted(chunk_counts.items(), key=lambda x: x[1], reverse=True)[:15]

    plt.figure(figsize=(12, 6))
    sns.barplot(x=[k for k, _ in sorted_counts], y=[v for _, v in sorted_counts], palette="viridis")
    plt.xticks(rotation=45, ha="right", fontsize=9)
    plt.title("📦 Top 15 Files by Chunk Count", fontsize=14)
    plt.xlabel("Filename", fontsize=12)
    plt.ylabel("Chunk Count", fontsize=12)
    plt.grid(True, linestyle="--", alpha=0.5)
    plt.tight_layout()
    plt.show()

########################################################################################
# Graphcodebert embeddings

# def get_graphcodebert_embeddings(code_snippet):
  
#   # Load tokenizer and model
#     tokenizer = RobertaTokenizer.from_pretrained("microsoft/graphcodebert-base")
#     model = RobertaModel.from_pretrained("microsoft/graphcodebert-base")
#     model.eval()

#     # Move model to GPU if available
#     device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
#     model.to(device)
    
#     # Tokenize input (truncate if longer than 512 tokens)
#     tokens = tokenizer(code_snippet, return_tensors="pt", truncation=True, padding=True)
#     tokens = {k: v.to(device) for k, v in tokens.items()}

#     # Get embeddings
#     with torch.no_grad():
#         outputs = model(**tokens)

#     # Use [CLS] token embedding (position 0)
#     cls_embedding = outputs.last_hidden_state[:, 0, :]  # Shape: [1, 768]
#     embedding_vector = cls_embedding.squeeze().cpu().numpy()

#     # Show result
#     # print("✅ Embedding shape:", embedding_vector.shape)
#     # print("🔹 First 10 values:\n", embedding_vector[:10])
#     return embedding_vector

# ########################################################################################
# # Vector DB storage

# def store_in_faiss(embeddings_json, index_type, metadata_file, index_file, store_metadata=True):
#     embedding_vectors = [item['embeddings'] for item in embeddings_json]
#     function_ids = [item['function_id'] for item in embeddings_json]

#     try:
#         vectors = np.vstack(embedding_vectors).astype("float32")  # shape (n, d)
#         faiss.normalize_L2(vectors)  # now cosine similarity ≈ dot product

#         dimension = vectors.shape[1]  # e.g., 768
#         if index_type == 'cosine':
#             index = faiss.IndexFlatIP(dimension)  # IP = inner product = cosine similarity (after normalization)
#             index.add(vectors)  # store embeddings
#             faiss.write_index(index, index_file)
#         elif index_type == 'euclidean':
#             index = faiss.IndexFlatL2(dimension)
#             index.add(vectors)  # store embeddings
#             faiss.write_index(index, index_file)
        
#         if store_metadata:
#             with open(metadata_file, "wb") as f:
#                 pickle.dump(function_ids, f)
#     except Exception as e:
#         print(f"Error while storing in FAISS: {e}")
    