from collections import defaultdict
from pydriller import Repository
import numpy as np
from git import Repo
import os
import ast

CODE_ROOT_FOLDER="zeeguu\\"
CUT_STRING="zeeguu.core.model"
MODULES = ["api","model"]
DEPTH = 4

from git import Repo
import os

CODE_ROOT_FOLDER = "zeeguu\\"
REPO_DIR = 'https://github.com/zeeguu/api'
if not os.path.exists("zeeguu"):
  Repo.clone_from(REPO_DIR, "zeeguu")

def print_out_commit_details(commits):
  for commit in commits:
      print(commit)
      for each in commit.modified_files:
          print(f"{commit.author.name} {each.change_type} {each.filename}\n -{each.old_path}\n -{each.new_path}")

def file_path(file_name):
    return CODE_ROOT_FOLDER+file_name

def module_name_from_file_path(full_path):

    path = Path(full_path)

    try:
        relative = path.relative_to(CODE_ROOT_FOLDER)
    except ValueError:
        return None

    file_name = str(relative)
    file_name = file_name.replace("\\__init__.py","")
    file_name = file_name.replace("/", ".").replace("\\", ".")
    file_name = file_name.replace(".py","")

    return file_name



def imports_from_file(file):
  
    all_imports = []
    with open(file, "r", encoding="utf-8", errors="ignore") as f:
        source = f.read()
    tree = ast.parse(source)

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            
            for alias in node.names:
                
                if alias.name:
                    all_imports.append(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                all_imports.append(node.module)
    return all_imports

import pathlib
from pathlib import Path
import networkx as nx

def dependencies_graph(code_root_folder):
    files = Path(code_root_folder).rglob("*.py")

    G = nx.Graph()

    for file in files:
        file_path = str(file)

        module_name = module_name_from_file_path(file_path)
        if module_name :
            if module_name not in G.nodes:
                G.add_node(module_name)

            for each in imports_from_file(file_path):
                if each:
                    G.add_edge(module_name, each)

    return G

import matplotlib.pyplot as plt

# a function to draw a graph
def draw_graph(G, size,node_labels = None, edge_labels = None, node_sizes=1000, node_colors=None, sm=None):
    fig, ax = plt.subplots(figsize=size)
    pos = nx.spring_layout(G, k=50, iterations=20, seed=42)
# Create edge weights 
    weights = [G[u][v].get("weight", 1) for u, v in G.edges()]
    max_w = max(weights) if weights else 1

# Normalize weights
    widths = [
        2 * (w / max_w)
        for w in weights
    ]
    nx.draw_networkx(
        G, 
        pos=pos, 
        # labels=node_labels,
        with_labels=True, 
        width=widths,
        connectionstyle='arc3, ' \
        'rad = 0.1', 
        node_size=node_sizes, 
        node_color=node_colors
        )
    
    if edge_labels:
        # nx.draw_networkx_edge_labels(G, pos, edge_labels,  ax=ax, connectionstyle='arc3, rad = 0.1')
        fig.colorbar(sm, ax=ax, label="Churn rate \n Commits/LOC")


    plt.show()

def linesOfCode(filePath):
    with open(filePath, "r", encoding="utf-8", errors="ignore") as file:
        lines = file.readlines()
    return len(lines)

def relevant_module(module_name):

  if not module_name:
    return False

  if "test" in module_name:
    return False


  if module_name.startswith(CUT_STRING+"."):
    return True

  return False

# extracts the parent of depth X
def top_level_package(module_name, depth=1):
    components = module_name.split(".")
    return ".".join(components[:depth]).replace(CUT_STRING+".", "")


import operator
def dependencies_digraph(code_root_folder):
    idk = 0
    checkedFiles = []
    files = Path(code_root_folder).rglob("*.py")
    fileSizes = defaultdict(int)
    G = nx.DiGraph()
    

    for file in files:
        file_path = str(file)
        

        source_module = module_name_from_file_path(file_path)
        
        if not relevant_module(source_module):
          continue
        if source_module not in G.nodes:
            
            G.add_node(source_module)
            

            level = top_level_package(source_module, DEPTH)
 
            if (not (file in checkedFiles)):
                if level in fileSizes:
                    fileSizes[level]=linesOfCode(file_path)+fileSizes[level]
                else :
                    fileSizes[level]=linesOfCode(file_path)
            checkedFiles.append(file)


        for target_module in imports_from_file(file_path):

            if relevant_module(target_module):
                
                level = top_level_package(source_module, DEPTH)

                    
                # if operator.contains(level,"friendship"):

                if (not (file in checkedFiles)):
                    if level in fileSizes and not (file in checkedFiles) :
                        fileSizes[level]=linesOfCode(file_path)+fileSizes[level]
                    else :
                        fileSizes[level]=linesOfCode(file_path)
                # if target_module and  operator.contains(target_module, "zeeguu.logging") and source_module and operator.contains(source_module, "core"):
                #     idk = idk+1

                G.add_edge(source_module, target_module)
                checkedFiles.append(file)

    return G, fileSizes
# Looking at the directed graph
DG, fileSizes = dependencies_digraph(CODE_ROOT_FOLDER)



# draw_graph(DG, (40,40))

def abstracted_to_top_level(G, depth=1):
    aG = nx.DiGraph()
    for each in G.edges():
        src = top_level_package(each[0], depth)
        dst = top_level_package(each[1], depth)


        if src != dst:

            if aG.has_edge(src, dst):
                aG[src][dst]["weight"] += 1
            else:
                aG.add_edge(src, dst, weight=1)

    return aG

def filter_nodes_by_loc_and_churnRate(G, fileSizes,churnRate=None, min_loc=1, min_churn=0):
    H = nx.DiGraph()

    for node in G.nodes():
        if churnRate:
            if fileSizes.get(node, 0) >= min_loc or churnRate.get(node, 0) >= min_churn:
                H.add_node(node)
        # else:
        #     if fileSizes.get(node, 0) >= min_loc:
        #         H.add_node(node)
    for u, v, data in G.edges(data=True):
        if u in H.nodes and v in H.nodes:
            H.add_edge(u, v, **data)

    return H

def filter_edges_by_weight(G, min_weight=1):
    H = nx.DiGraph()

    H.add_nodes_from(G.nodes(data=True))

    for u, v, data in G.edges(data=True):
        if data.get("weight", 0) >= min_weight:
            H.add_edge(u, v, **data)

    return H

def remove_isolated_nodes(G):
    return G.subgraph([n for n in G.nodes() if G.degree(n) > 0]).copy()

# ADG = abstracted_to_top_level(DG, DEPTH)
# sizes = []




# edge_labels = nx.get_edge_attributes(ADG, "weight")
# # draw_graph(ADG, (30,30), edge_labels=edge_labels, node_sizes = sizes)
# # for i in ADG.nodes:

BDG = abstracted_to_top_level(DG, DEPTH)



# BDG = filter_nodes_by_loc_and_churnRate(BDG, fileSizes, min_loc=300)


# BDG = filter_edges_by_weight(BDG, min_weight=1)

# BDG = remove_isolated_nodes(BDG)

sizes = []

import math



for node in BDG.nodes():
        # sizes.append(fileSizes[node]/10)
    size = fileSizes[node]
    sizes.append(1 * math.log(size + 1)** 4)

edge_labels = nx.get_edge_attributes(BDG, "weight")
# draw_graph(ADG, (20,20), edge_labels=edge_labels, node_sizes = sizes)
# for i in ADG.nodes:
draw_graph(BDG, (100,100), edge_labels=nx.get_edge_attributes(BDG, "weight"), node_sizes=sizes)
# for i in ADG.nodes:

# Churn code
from collections import defaultdict
from pydriller import ModificationType

commit_counts = {}

for commit in Repository("zeeguu").traverse_commits():
    for modification in commit.modified_files:

        new_path = modification.new_path
        old_path = modification.old_path
        try:
            if modification.change_type == ModificationType.RENAME:
                commit_counts[new_path]=commit_counts.get(old_path,0)+1
                commit_counts.pop(old_path)

            elif modification.change_type == ModificationType.DELETE:
                commit_counts.pop(old_path, '')

            elif modification.change_type == ModificationType.ADD:
                commit_counts[new_path] = 1

            else: # modification to existing file1
                    commit_counts [old_path] += 1
        except Exception as e:
            print("something went wrong with: " + str(modification))
            pass

sorted(commit_counts.items(), key=lambda x:x[1], reverse=True)



package_activity = defaultdict(int)

for path, count in commit_counts.items():
    if ".py" in str(path):
        mod = module_name_from_file_path(path)
        if not mod:
            continue
        l2_module = top_level_package(mod, DEPTH-1).replace("core.model.", "")#core.

        package_activity[l2_module] += count

sorted_sizes = sorted(package_activity.items(), key=lambda x: x[1], reverse=True)


package_activity = defaultdict(
    int,
    {k: v for k, v in package_activity.items() if v > 2}
)
# BDG = filter_nodes_by_loc_and_churnRate(BDG, fileSizes, min_loc=300)

# BDG = filter_edges_by_weight(BDG, min_weight=1)

# BDG = remove_isolated_nodes(BDG)



color = []
colorMap = defaultdict(int)
values = []

for n in BDG.nodes():
    if fileSizes[n] < 1:
        print(n)
    else:
        v = package_activity[n]/fileSizes[n]
        colorMap[n] = v
        values.append(v)
        

# min_v = min(values)
# max_v = max(values)

# for n in BDG.nodes():
#     if fileSizes[n] > 0:
#         v = colorMap[n]
#         colorMap[n] = (v - min_v) / (max_v - min_v + 1e-9)

BDG = filter_nodes_by_loc_and_churnRate(BDG, fileSizes, colorMap, min_loc=500, min_churn=0.2)
BDG = remove_isolated_nodes(BDG)

sizes = []
color = []
for node in BDG.nodes():
    size = fileSizes[node]
    sizes.append(1 * math.log(size + 1)** 4)
    color.append(package_activity[node]/fileSizes[node])    



max_churn = max(color) if color else 1

# normalized = [c / max_churn for c in color]
# normalized_churn = [c / max_churn for c in color]

cmap = plt.cm.Reds
# node_colors = [cmap(value) for value in normalized_churn]

# sm = plt.cm.ScalarMappable(cmap=cmap, norm=plt.Normalize(vmin=0, vmax=max_churn))
# sm.set_array([])
norm = plt.Normalize(vmin=0, vmax=max_churn)

node_colors = [cmap(norm(c)) for c in color]

sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
sm.set_array([])

print(fileSizes)
# print(colorMap)
print(package_activity)


for node in BDG.nodes():

    loc = fileSizes.get(node, 0)
    churn = package_activity.get(node, 0) / loc if loc > 0 else 0

    BDG.nodes[node]["loc"] = loc
    BDG.nodes[node]["churn"] = churn
node_labels = {
    node: f"{node}\nLOC: {data['loc']}\nChurn: {data['churn']:.2f}"
    for node, data in BDG.nodes(data=True)
}

from collections import defaultdict

# Nodes above churn threshold
high_churn_nodes = {
    node for node, data in BDG.nodes(data=True)
    if data.get("churn", 0) >= 0.19
}
high_churn_nodes.add("friend")

print("High churn nodes:")
print(high_churn_nodes)

# Collect commit titles for each node
node_commit_titles = defaultdict(list)

for commit in Repository("zeeguu").traverse_commits():
    for modification in commit.modified_files:
        path = modification.new_path or modification.old_path

        if path and path.endswith(".py"):
            mod = module_name_from_file_path(path)
            if not mod:
                continue

            package = top_level_package(mod, DEPTH-1).replace("core.model.", "")

            if package in high_churn_nodes:
                node_commit_titles[package].append(
                    (
                        commit.committer_date,
                        f"{commit.hash[:8]} - {commit.msg}"
                    )
                )

# Print results
for node, titles in node_commit_titles.items():
    print(f"\n=== {node} (churn={BDG.nodes[node]['churn']:.2f}) ===")

    for title in sorted(set(titles)):   # removes duplicates
        print("-", title)

draw_graph(BDG, (50,50),node_labels=node_labels, edge_labels=nx.get_edge_attributes(BDG, "weight"), node_sizes=sizes, node_colors=node_colors, sm=sm)