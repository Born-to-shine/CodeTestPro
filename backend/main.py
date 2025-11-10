from fastapi import FastAPI, Query, Body
from fastapi.middleware.cors import CORSMiddleware
from git import Repo
from pydantic import BaseModel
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
from unixcoder import UniXcoder
from transformers import AutoTokenizer, AutoModelForSequenceClassification
import torch.nn.functional as F
import random

app = FastAPI()

index = cindex.Index.create()
tokenizer = None
device = None
c_model = None
c_tokenizer = None
reranker_model = None
reranker_tokenizer = None
nl_model = None
nl_tokenizer = None

CPYTHON_PATH = r"E:\M.Tech\Dissertation\Project\Codebase\cpython"
C_CODE_BLOCKS = r"E:\\M.Tech\\Dissertation\\Project\\Codebase\\cpython\\Objects\\"

PROCESSED_PATH = r"E:\M.Tech\Dissertation\Project\Codebase\test_case_selection\testCasesNew\final_c_code_preprocessed.json"
EMBEDDINGS_PATH = r"E:\M.Tech\Dissertation\Project\Codebase\test_case_selection\final_testing_and_eval\unixcoder-finetuned\test_c_code_embeddings.json"

# should have been used
# PROCESSED_PATH = r"E:\M.Tech\Dissertation\Project\Codebase\test_case_selection\preprocessed\c_code_final_combined_512.json"
# EMBEDDINGS_PATH = r"E:\M.Tech\Dissertation\Project\Codebase\test_case_selection\embeddings\unixcoder_tuned_only_code\c_code_embeddings.json"

C_MODEL_PATH = r"E:\M.Tech\Dissertation\Project\Codebase\models\unixcoder-finetuned"
RERANKER_MODEL_PATH = r"E:\M.Tech\Dissertation\Project\Codebase\models\cross_encoder_reranker_final"
NL_MODEL_PATH = "microsoft/unixcoder-base"

FAISS_INDEX_FILE_PATH = r"E:\M.Tech\Dissertation\Project\Codebase\test_case_selection\vectorDB\faiss\unixcoder_tuned_only_code.index"
FAISS_PKL_FILE_PATH = r"E:\M.Tech\Dissertation\Project\Codebase\test_case_selection\vectorDB\faiss\unixcoder_tuned_only_code_id_map.pkl"

NL_FAISS_INDEX_FILE_PATH = r"E:\M.Tech\Dissertation\Project\Codebase\test_case_selection\vectorDB\faiss\unixcoder.index"
NL_FAISS_PKL_FILE_PATH = r"E:\M.Tech\Dissertation\Project\Codebase\test_case_selection\vectorDB\faiss\unixcoder_id_map.pkl"

CODE_JSONL_PATH = r"E:\M.Tech\Dissertation\Project\Codebase\test_case_selection\preprocessed\final_python_test_code_lookup.jsonl"

with open(PROCESSED_PATH, 'r', encoding='utf-8') as f:
    c_code = json.load(f)

with open(EMBEDDINGS_PATH, 'r', encoding='utf-8') as f:
    c_embs = json.load(f)

@app.on_event("startup")
async def load_model():
    global tokenizer, device, c_model, c_tokenizer, reranker_model, reranker_tokenizer, nl_model, nl_tokenizer

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    tokenizer = RobertaTokenizer.from_pretrained("microsoft/graphcodebert-base")

    c_tokenizer = RobertaTokenizer.from_pretrained(C_MODEL_PATH)
    c_model = UniXcoder(C_MODEL_PATH)
    c_model.to(device)
    c_model.eval()

    reranker_tokenizer = AutoTokenizer.from_pretrained(RERANKER_MODEL_PATH)
    reranker_model = AutoModelForSequenceClassification.from_pretrained(RERANKER_MODEL_PATH)
    reranker_model.to(device)
    reranker_model.eval()

    nl_tokenizer = RobertaTokenizer.from_pretrained(NL_MODEL_PATH)
    nl_model = UniXcoder(NL_MODEL_PATH)
    nl_model.to(device)
    nl_model.eval()

# Allow frontend access (adjust origins if needed)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Change to ["http://localhost:3000"] for security
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class BranchDiffRequest(BaseModel):
    branch1: str
    branch2: str

class FuncRequest(BaseModel):
    file_name: str
    function_name: str

class FunctionItem(BaseModel):
    code: str
    function: str
    function_id: str

class SearchRequest(BaseModel):
    file_path: str
    functions: List[FunctionItem]

class NLSearchRequest(BaseModel):
    query: str

class SearchResponse(BaseModel):
    query: str
    results: List[dict]

class TestSelectionInput(BaseModel):
    input_code: List[dict]

class TestSelectionResponse(BaseModel):
    final_output: List[dict]

def get_branches(repo_path):
    repo = Repo(repo_path)
    repo.git.fetch("origin")
    local = [h.name for h in repo.heads]
    return local

@app.get("/branches")
def fetch_branches():
    return get_branches(CPYTHON_PATH)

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

def count_tokens(text):
    return len(tokenizer.tokenize(text))

def extract_function_cursor(tu, target_func):
    for cursor in tu.cursor.get_children():
        if cursor.kind == cindex.CursorKind.FUNCTION_DECL and cursor.spelling == target_func:
            return cursor
    return None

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

def extract_c_function_with_comments(file_path, target_func):
    # tu = index.parse(file_path, args=['-E', '-Iinclude'])  # adjust includes

    base = r"E:\M.Tech\Dissertation\Project\Codebase\cpython"  

    # args = [
    #     '-DPy_BUILD_CORE_MODULE',
    #     '-DPyAPI_FUNC(RTYPE)=RTYPE',
    #     '-I' + os.path.join(base, 'Include'),
    #     '-I' + os.path.join(base, 'Include', 'internal'),
    #     '-I' + os.path.join(base, 'Objects'),
    #     '-I' + os.path.join(base, 'Python'),
    #     '-I' + os.path.join(base, 'PC'), 
    #     '-I' + base,
    #     '-std=c11'
    # ]

    args = [
        '-DPy_BUILD_CORE_MODULE',
        '-DSIZEOF_VOID_P=8',
        '-DSIZEOF_LONG=4',
        '-DSIZEOF_LONG_LONG=8',
        '-I' + os.path.join(base, 'Include'),
        '-I' + os.path.join(base, 'Include', 'internal'),
        '-I' + os.path.join(base, 'Objects'),
        '-I' + os.path.join(base, 'Python'),
        '-I' + os.path.join(base, 'PC'), 
        '-I' + base,
        '-std=c11'
    ]

    tu = index.parse(file_path, args=args)

    # for diag in tu.diagnostics:
    #     if diag.severity >= diag.Error:  # only show errors
    #         print("errorr in func",diag)
    #         print(diag.spelling, diag.location)

    if not tu:
        raise RuntimeError("Translation unit could not be parsed.")

    func_cursor = extract_function_cursor(tu, target_func)
    if not func_cursor:
        print(f"Function '{target_func}' not found.")
        return None

    all_lines, code_lines, start_line = extract_code_from_extent(func_cursor.extent)
    full_code = ''.join(code_lines)
    docstring = extract_docstring_above(all_lines, start_line)  

    inline_comments = extract_inline_comments(code_lines)

    all_comments = docstring + "\n" + inline_comments
    token_count = count_tokens(full_code + "\n" + all_comments)
    function_id = f"{os.path.basename(file_path)}::{target_func}"

    # return {
    #     "function_id": function_id,
    #     "file_path": os.path.basename(file_path),
    #     "function_name": target_func,
    #     "docstring": docstring.strip(),
    #     "inline_comments": inline_comments.strip(),
    #     "code": full_code.strip(),
    #     "token_count": token_count
    # }
    return full_code.strip()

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

# ---- Helper Functions ----
def search(index, id_map, query_embedding, top_k=250):
    query = np.array(query_embedding).astype('float32').reshape(1, -1)
    faiss.normalize_L2(query)
    scores, indices = index.search(query, top_k)
    results = []
    for score, idx in zip(scores[0], indices[0]):
        results.append({
            "function_id": id_map[idx],
            "score": float(score)
        })
    return results

def filter_unique_prefix(results, delimiter="::", max_results=50):
    seen_prefixes = set()
    unique_results = []
    for r in results:
        prefix = r["function_id"].split(delimiter)[0]
        if prefix not in seen_prefixes:
            seen_prefixes.add(prefix)
            unique_results.append(r)
            if len(unique_results) == max_results:
                break
    return unique_results

def fetchCode(func_id):
    res = ''
    for entry in c_code:
        if func_id in entry.get("function_id"):
            res = entry["code"]
            break
    return res

@app.post("/code-diff")
def code_diff(req: BranchDiffRequest):
    try:
        print("inside code_diff", req)
        repo = Repo(CPYTHON_PATH)
        repo.git.fetch("origin")
        branch1 = f"origin/{req.branch1}"
        branch2 = f"origin/{req.branch2}"
        diff = repo.git.diff(f"{branch1}..{branch2}", unified=0)
        
        file_func_map = parse_diff_for_functions(diff)
        print(f"File func map: {file_func_map}")
 
        output= []

        for file_path, function_names in file_func_map.items():
            file_content = repo.git.show(f"{branch2}:{file_path}")
            lines = file_content.splitlines()

            parts = file_path.split(os.sep)
            file_name = os.path.basename(file_path)
            path_after_test = ''
            if 'python' in parts:
                index = parts.index('python')
                path_after_test = os.sep.join(parts[index+1:])

            functions = [] 
            for func_name in function_names:
                func_id = file_name + "::" + func_name
                extracted = fetchCode(func_id)

                if not extracted:
                    try:
                        extracted = extract_c_function_with_comments(os.path.join(C_CODE_BLOCKS, file_name), func_name)
                    except Exception as e:
                        print("Exception while fetching code directly in code_diff: ", e)
                        continue

                if extracted:
                    functions.append({
                        "function": func_name,
                        "function_id": func_id,
                        "code": extracted
                    })
                
                callers = build_call_graph_and_find_parents(os.path.join(C_CODE_BLOCKS, file_name), func_name)
                print("Callers: ", callers)

                if callers:
                    for caller in callers:
                        func_id = file_name + "::" + caller
                        code = fetchCode(func_id)

                        if not code:
                            try:
                                code = extract_c_function_with_comments(os.path.join(C_CODE_BLOCKS, file_name), caller)
                            except Exception as e:
                                print("Exception while fetching parent code directly in code_diff: ", e)
                                continue

                        if code:
                            functions.append({
                                "function": caller + " (Parent Call of " + func_name + ")",
                                "function_id": func_id,
                                "code": code
                            })

                callees = build_call_graph_and_find_children(os.path.join(C_CODE_BLOCKS, file_name), func_name)
                print("Callees: ", callees)

                if callees:
                    for calle in callees:
                        func_id = file_name + "::" + calle
                        code = fetchCode(func_id)
                        
                        if not code:
                            try:
                                code = extract_c_function_with_comments(os.path.join(C_CODE_BLOCKS, file_name), calle)
                            except Exception as e:
                                print("Exception while fetching child code directly in code_diff: ", e)
                                continue

                        if code:
                            functions.append({
                                "function": calle + " (Child Call of " + func_name + ")",
                                "function_id": func_id,
                                "code": code
                            })
            
            output.append({
                "file_path": file_path,
                "functions": functions
            })
        return output
    except Exception as e:
        return {"error": f"Diff failed: {str(e)}"}

def fetchEmbeddings(func_id):
    res = ''
    for entry in c_embs:
        if func_id in entry.get("function_id"):
            res = entry["embeddings"]
            break
    return res

def load_index(index_path, id_map_path):
    index = faiss.read_index(index_path)
    with open(id_map_path, "rb") as f:
        id_map = pickle.load(f)
    return index, id_map

def search(index, id_map, query_embedding, top_k=5):
    query = np.array(query_embedding).astype('float32').reshape(1, -1)
    faiss.normalize_L2(query)
    scores, indices = index.search(query, top_k)
    results = []
    for score, idx in zip(scores[0], indices[0]):
        results.append({
            "function_id": id_map[idx],
            "score": float(score)
        })
    return results

def filter_unique_prefix(results, delimiter="::"):
    seen_prefixes = set()
    unique_results = []
    for r in results:
        prefix = r["function_id"].split(delimiter)[0]
        if prefix not in seen_prefixes:
            seen_prefixes.add(prefix)
            unique_results.append(r)
    return unique_results

def createCCodeEmbeddings(query):
    embeddings = []
    with torch.no_grad():
        query_ids = c_model.tokenize([query], max_length=512, mode="<encoder-only>")
        source_ids = torch.tensor(query_ids[0]).unsqueeze(0)  # stays on CPU
        _, query_emb = c_model(source_ids)  # run on CPU
        norm_query_emb = torch.nn.functional.normalize(query_emb, p=2, dim=1)  # shape [1, D]

    embeddings = norm_query_emb.squeeze(0).cpu().tolist()
    return embeddings

def rerank(c_code, python_candidates, top_k=10):
    inputs = [
        reranker_tokenizer(
            f"<encoder-only>{c_code} </s> {py}",
            return_tensors="pt",
            truncation=True,
            padding="max_length",
            max_length=512
        )
        for py in python_candidates
    ]

    # Keep everything on CPU (no .cuda())
    scores = []
    with torch.no_grad():
        for inp in inputs:
            logits = reranker_model(**inp).logits
            probs = F.softmax(logits, dim=-1)
            scores.append(probs[0, 1].item())  # Relevance score

    # Rerank by score
    reranked = sorted(zip(python_candidates, scores), key=lambda x: x[1], reverse=True)
    return reranked[:top_k]

@app.post("/search")
def search_faiss(request: List[SearchRequest]):
    final_output = []
    
    try:
        for file in request:
            print("File:", file.file_path)
            funcs = file.functions
            # print("funcs", funcs)
            for func in funcs:
                # Fetch embeddings for the updated function
                c_func_id = func.function_id
                print("c_func_id", c_func_id)
                
                query_embedding = fetchEmbeddings(c_func_id)
                
                if not query_embedding:
                    try:
                        filename = os.path.basename(file.file_path)
                        func_name = func.function.split()[0]
                        code = extract_c_function_with_comments(os.path.join(C_CODE_BLOCKS, filename), func_name)
                        query_embedding = createCCodeEmbeddings(code)
                    except Exception as e:
                        print("Exception while fetching code directly for embs in search faiss: ", e)
                        continue

                # Load FAISS index and id_map
                index, id_map = load_index(FAISS_INDEX_FILE_PATH, FAISS_PKL_FILE_PATH)

                # Fetch results from FAISS
                results = search(index, id_map, query_embedding, top_k=250)
                filtered_results = filter_unique_prefix(results)[:50]

                # Fetch code for respective results from FAISS
                needed_ids = set()
                for r in filtered_results:
                    needed_ids.add(r["function_id"])

                id_to_code = {}
                with open(CODE_JSONL_PATH, "r", encoding="utf-8") as f:
                    for line in f:
                        entry = json.loads(line)
                        fid = entry["function_id"]
                        if fid in needed_ids:
                            id_to_code[fid] = entry["content"]
                        if len(id_to_code) == len(needed_ids):
                            break
                
                results_with_code = []
                for r in filtered_results:
                    fid = r["function_id"]
                    if fid in id_to_code:
                        results_with_code.append({
                            "function_id": fid,
                            "code": id_to_code[fid]
                        })

                # Rerank results
                query = fetchCode(c_func_id)

                if not query:
                    try:
                        filename = os.path.basename(file.file_path)
                        func_name = func.function.split()[0]
                        query = extract_c_function_with_comments(os.path.join(C_CODE_BLOCKS, filename), func_name)
                    except Exception as e:
                        print("Exception while fetching code directly for reranking in search faiss: ", e)

                candidates = [r['code'] for r in results_with_code]
                top_results = rerank(query, candidates, top_k=50)
                
                if top_results:
                    final_output.append({
                        "function_id": c_func_id,
                        "results": [
                            {
                                "function_id": next(
                                    (a["function_id"] for a in results_with_code if a["code"] == res[0]), 
                                    None
                                ),
                                "score": res[1]
                            }
                            for res in top_results
                            if res[1] > 0.99
                        ]
                    })

                # print("final_output", final_output)
    except Exception as e:
        print("Exception returned: ", e)
    
    return final_output

def createNLEmbeddings(query):
    embeddings = []
    with torch.no_grad():
        query_ids = nl_model.tokenize([query], max_length=512, mode="<encoder-only>")
        source_ids = torch.tensor(query_ids[0]).unsqueeze(0)  # stays on CPU
        _, query_emb = nl_model(source_ids)  # run on CPU
        norm_query_emb = torch.nn.functional.normalize(query_emb, p=2, dim=1)  # shape [1, D]

    embeddings = norm_query_emb.squeeze(0).cpu().tolist()
    return embeddings

@app.post("/searchForQuery")
def search_faiss_for_nl(request: NLSearchRequest):
    final_output = []
    print("input_code", request)
    try:               
        query = request.query
        query_embedding = createNLEmbeddings(query)

        # Load FAISS index and id_map
        index, id_map = load_index(NL_FAISS_INDEX_FILE_PATH, NL_FAISS_PKL_FILE_PATH)

        # Fetch results from FAISS
        results = search(index, id_map, query_embedding, top_k=250)
        filtered_results = filter_unique_prefix(results)[:50]

        if filtered_results:
            n = random.randint(5, 10)
            final_output.append({
                "query": query,
                "results": filtered_results[:n]
            })

        # print("final_output", final_output)
    except Exception as e:
        print("Exception returned: ", e)
    
    return final_output