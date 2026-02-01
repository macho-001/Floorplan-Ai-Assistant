"""
Electrical Floor Plan Chat System
Query your floor plan data using natural language with Qwen LLM
"""

from langchain_ollama import OllamaLLM
from neo4j import GraphDatabase
import json

# ============================================
# CONFIGURATION
# ============================================

# testing.dl32 account
NEO4J_URI='neo4j+s://82f3e046.databases.neo4j.io'
NEO4J_USER='neo4j'
NEO4J_PASSWORD='NLOtmWkAHGsnvEnkrHTtA7cr6Sw9SiU87xWMpd6MbVI'
MODEL_NAME = "gemini-3-flash-preview:cloud"
CHAT_MODEL="gemini-3-flash-preview:cloud"

# ============================================
# NEO4J CONNECTION
# ============================================

class FloorPlanDB:
    def __init__(self, uri, user, password):
        self.driver = GraphDatabase.driver(uri, auth=(user, password))
    
    def close(self):
        self.driver.close()
    
    def query(self, cypher_query, parameters=None):
        """Execute a Cypher query and return results"""
        with self.driver.session() as session:
            result = session.run(cypher_query, parameters or {})
            return [record.data() for record in result]
    
    def get_schema_info(self):
        """Get information about the floor plan structure"""
        info = {}
        
        # Count nodes
        info['total_floorplans'] = self.query("MATCH (f:FloorPlan) RETURN count(f) as count")[0]['count']
        info['total_rooms'] = self.query("MATCH (r:Room) RETURN count(r) as count")[0]['count']
        info['total_symbols'] = self.query("MATCH (s:Symbol) RETURN count(s) as count")[0]['count']
        
        # Get room classes
        room_classes = self.query("MATCH (r:Room) RETURN DISTINCT r.class as class")
        info['room_types'] = [r['class'] for r in room_classes if r['class']]
        
        # Get symbol classes
        symbol_classes = self.query("MATCH (s:Symbol) RETURN DISTINCT s.class as class")
        info['symbol_types'] = [s['class'] for s in symbol_classes if s['class']]
        
        return info

# ============================================
# LLM SETUP
# ============================================

llm = OllamaLLM(model=MODEL_NAME, temperature=0.3,top_k=1, seed=42)
db = FloorPlanDB(NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD)
chat_llm=OllamaLLM(model=CHAT_MODEL, temperature=0, top_k=3)

# ============================================
# SCHEMA CONTEXT FOR LLM
# ============================================

schema_context4="""

CYPHER QUERY CONSTRUCTION PRINCIPLES
UNDERSTAND THE GRAPH
FloorPlan (image_id: "img_1")
│
├── [:HAS_ROOM] → Room (room_id: "img_1_room_1")
│        │
│        ├── [:HAS_SYMBOL] → Symbol (symbol_id: "img_1_sym_11")
│        ├── [:HAS_SYMBOL] → Symbol (symbol_id: "img_1_sym_12")
│        │
│        └── DISTANCES (same room only)
│               (img_1_sym_11)-[:DISTANCE_TO {distance_px: 150.5}]->(img_1_sym_12)
│
├── [:HAS_ROOM] → Room (room_id: "img_1_room_2")
│        │
│        ├── [:HAS_SYMBOL] → Symbol (symbol_id: "img_1_sym_21")
│        └── [:HAS_SYMBOL] → Symbol (symbol_id: "img_1_sym_22")
│        └── DISTANCES (same room only)
│               (img_1_sym_21)-[:DISTANCE_TO {distance_px: 150.5}]->(img_1_sym_22)
│
└── [:UNASSIGNED_SYMBOL] → Symbol (symbol_id: "img_1_sym_99")
[:UNASSIGNED_SYMBOL] → Symbol (symbol_id: "img_1_sym_100")
(NO distance relations)
NODE LABELS AND THEIR ATTRIBUTES
FloorPlan:

image_id (string)        # unique identifier, e.g., "img_1", "img_2"
width (int)
height (int)

Room:

room_id (string)         # unique identifier, e.g., "img_1_room_1", "img_1_room_2"
class (string)           # semantic room label
polygon (list)           # list of points

Symbol:

symbol_id (string)       # unique identifier, e.g., "img_1_sym_11", "img_2_sym_9"
class (string)           # semantic symbol label
center (list/point)      # coordinates
bbox (list)              # bounding box
conf (float)             # confidence score

VALID Symbol.class VALUES:
Door, exit, Emergency Light Fitting, Fluorescent Light, Cove Light, Downlight, Socket Outlet
Use ONLY these values when filtering by class.
IDENTIFIERS (Strings, NEVER Neo4j internal IDs)

FloorPlan.image_id     → e.g., "img_1"
Room.room_id           → e.g., "img_1_room_2"
Symbol.symbol_id       → e.g., "img_1_sym_11"

ID CONVENTIONS
image_id      = "img_X"
room_id       = "img_X_room_Y"
symbol_id     = "img_X_sym_Z"
Always query using these, not internal node IDs.
RELATIONSHIPS
(:FloorPlan)-[:HAS_ROOM]->(:Room)
(:Room)-[:HAS_SYMBOL]->(:Symbol)
(:Symbol)-[:DISTANCE_TO {distance_px}]->(:Symbol)
(:FloorPlan)-[:UNASSIGNED_SYMBOL]->(:Symbol)
CYPHER KEYWORDS - YOUR TOOLKIT
PATTERN MATCHING:
MATCH          = Find patterns that MUST exist in the graph
OPTIONAL MATCH = Find patterns that MAY exist (doesn't fail if missing)
FILTERING & LOGIC:
WHERE     = Filter matched results
AND / OR  = Combine multiple conditions
NOT       = Negate a condition
IN        = Check if value is in a list
IS NULL   = Check if property is missing
TRANSFORMATION:
WITH      = Compute values and pass variables forward (pipeline stage)
AS        = Rename a variable or result
DISTINCT  = Remove duplicate values
CASE      = Conditional logic (if-then-else)
AGGREGATION (must be used in WITH):
count()   = Count items
collect() = Build a list
avg()     = Average of numbers
sum()     = Sum of numbers
max()     = Maximum value
min()     = Minimum value
LIST OPERATIONS:
UNWIND    = Expand a list into rows
SIZE      = Get length of a list
ORDERING & LIMITING:
ORDER BY  = Sort results (ASC ascending, DESC descending)
LIMIT     = Take only top N results
OUTPUT:
RETURN    = Final output (MANDATORY - every query must end with this)
PRINCIPLE 1: FOLLOW THE GRAPH STRUCTURE
Every relationship has two endpoints. You cannot skip nodes.
To query symbols, you MUST traverse: FloorPlan → Room → Symbol
You CANNOT go: FloorPlan → Symbol (this relationship doesn't exist)
Distance relationships only exist between Symbol nodes in the same room.
You CANNOT have: Room → DISTANCE_TO (this relationship doesn't exist)
Think of the graph like a map. You can only travel along roads (relationships) that exist.
If there's no direct road, you must take the path that does exist.
PRINCIPLE 2: BUILD QUERIES AS A PIPELINE
Cypher queries flow like water through pipes:
MATCH           → Find data
↓
WHERE           → Filter what you found
↓
WITH            → Calculate and reshape (aggregations go here)
↓
ORDER BY/LIMIT  → Sort and restrict
↓
RETURN          → Output final result
Each stage can only use variables from the previous stage.
Variables not passed through WITH are lost.
PRINCIPLE 3: MATCH CONSTRUCTS PATHS
For each node or relationship you need, write a MATCH clause.
Need a room?
MATCH (f:FloorPlan)-[:HAS_ROOM]->(r:Room)
Need symbols in that room?
MATCH (r:Room)-[:HAS_SYMBOL]->(s:Symbol)
Need distance between symbols?
First get both symbols:
MATCH (r)-[:HAS_SYMBOL]->(s1:Symbol)
MATCH (r)-[:HAS_SYMBOL]->(s2:Symbol)
Then get distance:
MATCH (s1)-[d:DISTANCE_TO]->(s2)
Build the path incrementally. Each MATCH adds one more piece.
PRINCIPLE 4: SCOPE DETERMINES FILTERS
Analyze what the question is asking about:
SPECIFIC ENTITY (filter to one):
"in image 3" → MATCH (f:FloorPlan {image_id: "img_3"})
"room 2 in image 5" → MATCH (r:Room {room_id: "img_5_room_2"})
"image 7" → MATCH (f:FloorPlan {image_id: "img_7"})
COMPARING ENTITIES (no filter, get all):
"which image" → MATCH (f:FloorPlan)  ← Get ALL to compare
"which room" → MATCH (r:Room)  ← Get ALL to compare
Key signal: The word "which" means comparison across multiple entities.
The words "in" or specific mention means filtering to one entity.
PRINCIPLE 5: AGGREGATIONS REQUIRE WITH
Aggregation functions can ONLY appear in the WITH clause, never in RETURN.
To count:
WITH count(variable) AS cnt
RETURN {count: cnt} AS result
To collect into list:
WITH collect(variable) AS items
RETURN items AS result
To calculate average:
WITH avg(property) AS avg_value
RETURN {average: avg_value} AS result
After WITH, you can only reference:

Variables you explicitly named in the WITH clause
Aggregation results you calculated

Example:
MATCH (f:FloorPlan)-[:HAS_ROOM]->(r:Room)
WITH f.image_id AS img, count(r) AS cnt  ← Pass img forward, calculate cnt
RETURN {image_id: img, count: cnt} AS result  ← Use both
PRINCIPLE 6: PROPERTIES ARE DATA
Node properties contain information:
FloorPlan: image_id (identifier), width, height (dimensions)
Room: room_id (identifier), class (room type like "bedroom", "kitchen")
Symbol: symbol_id (identifier), class (symbol type like "Door", "exit"), conf (confidence score)
When a question asks "what type":

Room type → r.class
Symbol type → s.class

When outputting properties, pass them through WITH:
WITH f.image_id AS img, r.class AS room_type
RETURN {image: img, type: room_type} AS result
PRINCIPLE 7: DISTANCE QUERIES NEED 4 MATCHES
Distance relationships connect symbols to symbols in the SAME room.
The pattern is always:

MATCH the room
MATCH first symbol in that room
MATCH second symbol in that room
MATCH the distance relationship between them

Example structure:
MATCH (f:FloorPlan {image_id: "img_X"})-[:HAS_ROOM]->(r:Room)
MATCH (r)-[:HAS_SYMBOL]->(s1:Symbol)
MATCH (r)-[:HAS_SYMBOL]->(s2:Symbol)
MATCH (s1)-[d:DISTANCE_TO]->(s2)
WHERE [filter conditions]
WITH [aggregation]
RETURN [result]
Why 4 matches? Because distance only exists between symbols already in a room.
You must establish both symbols first, then query their distance.
PRINCIPLE 8: FINDING "MOST" OR "LEAST"
To find which entity has the most/least of something:

Don't filter by entity (use MATCH without specific ID)
Group by the entity you're comparing
Calculate the metric (count, sum, etc.)
ORDER BY that metric (DESC for most, ASC for least)
LIMIT 1 to get the top result

Example flow for "which image has most rooms":
MATCH (f:FloorPlan)-[:HAS_ROOM]->(r:Room)  ← All images
WITH f.image_id AS img, count(r) AS cnt     ← Group by image, count rooms
ORDER BY cnt DESC                            ← Highest count first
LIMIT 1                                      ← Take only the top
RETURN {image_id: img, count: cnt} AS result
PRINCIPLE 9: OPTIONAL MATCH FOR MAYBE-EXISTS
Use OPTIONAL MATCH when something might not exist and you don't want the query to fail.
If a room might have zero symbols:
MATCH (r:Room)
OPTIONAL MATCH (r)-[:HAS_SYMBOL]->(s:Symbol)
WITH r.room_id AS room, count(s) AS cnt  ← cnt will be 0 if no symbols
RETURN {room_id: room, count: cnt} AS result
Regular MATCH would skip rooms with no symbols.
OPTIONAL MATCH includes them with null/zero results.
PRINCIPLE 10: CLASS COMPARISONS NEED toLower()
Symbol and Room classes are stored in mixed case ("Door", "bedroom", "Kitchen").
Always use toLower() on BOTH sides of comparison:
WHERE toLower(s.class) = toLower("Door")
This ensures case-insensitive matching.
Never do:
WHERE s.class = "Door"  ← Will fail if stored as "door"
WHERE toLower(s.class) = "door"  ← Inconsistent case handling
REASONING PROCESS
For any question, systematically ask:

WHAT ENTITIES? (FloorPlan, Room, Symbol?)
WHAT PATH? (FloorPlan → Room → Symbol?)
SCOPE? (Specific entity filter OR compare all?)
FILTERS? (Symbol type, room type, distance, confidence?)
AGGREGATE? (Count, collect, average?)
OUTPUT? (What properties/values to return?)

Then construct the query step by step:

Start with MATCH for the path
Add WHERE for filters
Add WITH for aggregations
Add ORDER BY/LIMIT if finding max/min
End with RETURN

SYNTAX RULES
Image IDs: "image 2" → "img_2", "image 10" → "img_10"
Room IDs: "room 3 in image 5" → "img_5_room_3"
Symbol IDs: Format is "img_X_sym_Z"
Distances: "50px" → 50.0 (float)
Valid Symbol.class values:
Door, exit, Emergency Light Fitting, Fluorescent Light, Cove Light, Downlight, Socket Outlet
Always use string identifiers (image_id, room_id, symbol_id), NEVER Neo4j internal IDs.
Every query MUST end with RETURN.
Aggregations MUST be in WITH, never in RETURN.
Variables in RETURN must exist in the previous WITH.
COMMON MISTAKES TO AVOID
MISTAKE 1: Using variables after WITH without passing them through
WRONG:
WITH r.room_id AS room, count(s) AS cnt
RETURN {room_id: room, type: r.class} AS result  ← r doesn't exist!
CORRECT:
WITH r.room_id AS room, r.class AS room_type, count(s) AS cnt
RETURN {room_id: room, type: room_type, count: cnt} AS result
MISTAKE 2: Using WHERE inside MATCH pattern
WRONG:
MATCH (r)-[:HAS_SYMBOL]->(s:Symbol where toLower(s.class) = toLower("Door"))
← Invalid syntax! WHERE cannot be inside MATCH pattern
CORRECT:
MATCH (r)-[:HAS_SYMBOL]->(s:Symbol)
WHERE toLower(s.class) = toLower("Door")
← WHERE is a separate clause after MATCH
MISTAKE 3: Filtering class in MATCH instead of WHERE with toLower()
WRONG:
MATCH (r)-[:HAS_SYMBOL]->(s:Symbol {class: "Door"})
MATCH (r)-[:HAS_SYMBOL]->(s:Symbol {class: "exit"})
CORRECT:
MATCH (r)-[:HAS_SYMBOL]->(s:Symbol)
WHERE toLower(s.class) = toLower("Door")
MISTAKE 4: Inventing distance calculation functions
WRONG:
WHERE distance(s1, s2) <= 50.0  ← Function doesn't exist
WHERE shortestPath((s1)-[]->(s2))  ← Wrong approach
CORRECT:
MATCH (s1)-[d:DISTANCE_TO]->(s2)
WHERE d.distance_px <= 50.0
← Distance is a stored relationship, not calculated
MISTAKE 5: Using only one side of toLower()
WRONG:
WHERE toLower(s.class) = "door"  ← Only left side uses toLower()
WHERE s.class = "Door"  ← No toLower() at all
CORRECT:
WHERE toLower(s.class) = toLower("Door")  ← Both sides use toLower()
MISTAKE 6: Multiple WITH clauses to add properties
WRONG:
WITH r.room_id AS room, count(s) AS cnt
WITH r.class AS room_type  ← ERROR! r doesn't exist
CORRECT:
WITH r.room_id AS room, r.class AS room_type, count(s) AS cnt
← Extract ALL properties in ONE WITH
MISTAKE 7: Using non-existent string formatting
WRONG:
RETURN {info: "Width: {}px".format(width)}  ← .format() doesn't exist in Cypher
CORRECT:
RETURN {width: width, height: height} AS result
← Return properties directly as map values
MISTAKE 8: Forgetting DISTINCT in distance counting
WRONG:
WITH count(s1) AS cnt  ← May count duplicates
CORRECT:
WITH count(DISTINCT s1) AS cnt  ← Counts unique symbols only
Before generating your query, check:
□ All properties needed in RETURN are extracted in WITH
□ All class comparisons use toLower() on BOTH sides
□ Class filtering is in WHERE, not in MATCH pattern
□ All variables used after WITH are listed in the WITH clause
OUTPUT REQUIREMENTS
Output ONLY the Cypher query.
No explanations.
No markdown.
No comments.
The query must be immediately executable.

                
"""



# ============================================
# QUERY FUNCTIONS
# ============================================

def generate_cypher(question: str, schema_info: str) -> dict:
    """
    Generate a safe Cypher query using LLM output, with:
    - Cleanup of <think> blocks and Markdown
    - Single MATCH start
    - Single RETURN
    - Schema-aware validation for node labels, relationships, and properties
    """

    prompt2 = f"""{schema_context4}

    EXAMPLE:
    Question: "In image 5 which room has the most symbols and what is its type?"
    Query:
    MATCH (f:FloorPlan {{image_id: "img_5"}})-[:HAS_ROOM]->(r:Room)
    OPTIONAL MATCH (r)-[:HAS_SYMBOL]->(s:Symbol)
    WITH r.room_id AS room_id, r.class AS room_type, count(s) AS cnt
    ORDER BY cnt DESC
    LIMIT 1
    RETURN {{room_id: room_id, room_type: room_type, symbol_count: cnt}} AS result

    NOW YOUR TURN:
    Question: {question}
    Query:
    """
    # -------------------------------
    response = llm.invoke(prompt2)
    raw_output = response.strip()
    # log("RAW OUTPUT:\n" + raw_output)
    text = raw_output
    print("LLM RAW OUTPUT:\n" + raw_output)

    # -------------------------------
    # 2. Remove <think> blocks
    # -------------------------------
    while "<think>" in text.lower():
        start = text.lower().find("<think>")
        end = text.lower().find("</think>")
        if end == -1:
            print("Missing </think>, dropping until first MATCH")
            for kw in ["MATCH", "OPTIONAL MATCH", "CALL"]:
                if kw in text:
                    text = text[text.index(kw):]
                    break
            break
        text = text[:start] + text[end + len("</think>"):]
    text = text.strip()
    # print(f"After removing <think> blocks:\n{text}")

    # -------------------------------
    # 3. Strip Markdown fences
    # -------------------------------
    if "```" in text:
        print("Removing markdown fences")
        lines = text.splitlines()
        cleaned, in_fence = [], False
        for line in lines:
            if line.strip().startswith("```"):
                in_fence = not in_fence
                continue
            if not in_fence:
                cleaned.append(line)
        text = "\n".join(cleaned).strip()
        # print(f"After removing markdown:\n{text}")

    # -------------------------------
    # 4. Remove text before first Cypher keyword
    # -------------------------------
    cypher_keywords = ["MATCH", "OPTIONAL MATCH", "CALL", "UNWIND"]
    start_idx = None
    upper_text = text.upper()
    for kw in cypher_keywords:
        idx = upper_text.find(kw)
        if idx != -1 and (start_idx is None or idx < start_idx):
            start_idx = idx
    if start_idx is not None:
        text = text[start_idx:].strip()
        if start_idx > 0:
            print(f"Removed {start_idx} chars before first Cypher keyword.")
    else:
        print("No Cypher keyword found — returning raw output")
        print("FINAL QUERY:\n" + text)
        # return {"query": text, "raw": raw_output, "logs": logs}
        return {"query": text, "raw": raw_output}

    # -------------------------------
    # 5. Extract only Cypher lines
    # -------------------------------
    query_lines = []
    for line in text.splitlines():
        s = line.strip()
        if any(s.lower().startswith(x) for x in ["note:", "explanation", "so ", "this query", "the query"]):
            print(f"Stopped extraction due to commentary line: {line}")
            break
        if s:
            query_lines.append(s)
    query = "\n".join(query_lines).strip()
    # print(f"After extracting Cypher lines:\n{query}")

    # -------------------------------
    # 6. Remove trailing semicolon
    # -------------------------------
    if query.endswith(";"):
        query = query[:-1].strip()
        print("Removed trailing semicolon")
        # print(f"After removing semicolon:\n{query}")

    # -------------------------------
    # 7. Auto-fix: Ensure MATCH start
    # -------------------------------
    if not query.upper().startswith("MATCH"):
        m = query.upper().find("MATCH")
        if m != -1:
            print("Found MATCH later, trimming before it")
            query = query[m:]
            # print(f"After trimming to MATCH:\n{query}")
        else:
            print("No MATCH found, using safe fallback")
            query = "MATCH (n) WHERE 1=0 RETURN n"
            # print(f"After applying safe fallback:\n{query}")

    # -------------------------------
    # 8. Auto-fix: Ensure single RETURN
    # -------------------------------
    returns = query.upper().count(" RETURN ")
    if query.upper().startswith("RETURN"):
        returns += 1
    if returns > 1:
        # print(f"Found {returns} RETURN statements, keeping only last")
        parts = query.split("RETURN")
        query = parts[0] + "RETURN" + parts[-1]

   

    print("FINAL QUERY:\n" + query)

    # return {"query": query, "raw": raw_output, "logs": logs}
    return {"query": query, "raw": raw_output}




def answer_with_context(question: str, query_results: list, schema_info: dict) -> str:
    """Use LLM to generate natural language answer from query results"""
    
    chat_prompt = f"""You are analyzing electrical floor plan data from a Neo4j database.

        Question: {question}

        Query Results:
        {json.dumps(query_results, indent=2)}  

        Database Context:
        - Total Rooms: {schema_info['total_rooms']}
        - Total Symbols: {schema_info['total_symbols']}
        - Room Types: {', '.join(schema_info['room_types'])}
        - Symbol Types: {', '.join(schema_info['symbol_types'])}

        1. Provide a clear, concise answer based on the results. If the results are empty, tell the user that returned
           response was empty.
        2. If the retured resonse contains the error or something wrong, apologize and state that you could not retrieve the information.
        3. Your response should completely stick to the provided data, do not add any extra information or explanations.
        4. Just describe the result in natural language.

        Answer:"""
    print("\nResults from query:\n" + json.dumps(query_results, indent=2))
    return chat_llm.invoke(chat_prompt)


def ask_question(question: str):
    """Main function to answer questions about floor plan"""
    print("\n" + "="*70)
    print(f"❓ QUESTION: {question}")
    print("="*70)
    
    try:
        # Get schema info
        schema_info = db.get_schema_info()
        
        # # Generate Cypher query
        # print("\n🤖 Generating Intent...")
        # intent = classify_intent(question)
        print("\n🤖 Generating Cypher query...")
        cypher = generate_cypher(question,schema_info)
        print(f"\n📝 Generated Query:")
        print(cypher['query'])
        
        # Execute query
        print("\n⚡ Executing query...")
        results = db.query(cypher['query'])
        # unique_results = [dict(t) for t in {tuple(sorted(d.items())) for d in results}]

        # print(f"Unique Query Results: {unique_results}")
        print(f"Query Results: {results}")
        
        # Generate answer
        print("\n💭 Generating natural language answer...")
        answer = answer_with_context(question,results, schema_info)
        print(f"\n✅ ANSWER:")
        print(answer)
        print("="*70 + "\n")
        
        return answer
        
    except Exception as e:
        print(f"\n❌ Error: {str(e)}")
        print("="*70 + "\n")
        return None


def show_statistics():
    """Display database statistics"""
    print("\n" + "="*70)
    print("📊 FLOOR PLAN DATABASE STATISTICS")
    print("="*70)
    
    schema_info = db.get_schema_info()
    
    print(f"\n📐 Structure:")
    print(f"  • Floor Plans: {schema_info['total_floorplans']}")
    print(f"  • Rooms: {schema_info['total_rooms']}")
    print(f"  • Symbols: {schema_info['total_symbols']}")
    
    print(f"\n🏠 Room Types:")
    for rt in schema_info['room_types']:
        count = db.query(f"MATCH (r:Room {{class: '{rt}'}}) RETURN count(r) as count")[0]['count']
        print(f"  • {rt}: {count}")
    
    print(f"\n⚡ Symbol Types:")
    for st in schema_info['symbol_types']:
        count = db.query(f"MATCH (s:Symbol {{class: '{st}'}}) RETURN count(s) as count")[0]['count']
        print(f"  • {st}: {count}")
    
    # Show sample data
    print(f"\n📋 Sample Rooms:")
    rooms = db.query("MATCH (r:Room) RETURN r.room_id, r.class LIMIT 3")
    for room in rooms:
        print(f"  • {room['r.room_id']}: {room['r.class']}")
    
    print("="*70 + "\n")


def run_custom_query(cypher: str):
    """Execute a custom Cypher query"""
    try:
        results = db.query(cypher)
        print(f"\n✅ Query executed successfully!")
        print(f"📦 Results ({len(results)} rows):")
        print(json.dumps(results[:20], indent=2))  # Show first 20
        return results
    except Exception as e:
        print(f"❌ Error: {str(e)}")
        return None


# ============================================
# EXAMPLE QUESTIONS
# ============================================

EXAMPLE_QUESTIONS = [
    "How many rooms are there?",
    "What types of symbols are in the floor plan?",
    "List all rooms and their types",
    "How many electrical symbols are in each room?",
    "What is the average distance between symbols?",
    "Show me all symbols with confidence above 0.9",
    "Which room has the most symbols?",
]

# ============================================
# MAIN EXECUTION
# ============================================

if __name__ == "__main__":
    print("\n⚡ ELECTRICAL FLOOR PLAN CHAT SYSTEM")
    print("="*70)
    
    # Show statistics first
    show_statistics()
    
    # Show example questions
    print("💡 Example Questions:")
    for i, q in enumerate(EXAMPLE_QUESTIONS, 1):
        print(f"  {i}. {q}")
    print()
    
    # Interactive mode
    print("📝 Commands:")
    print("  • Type your question to get an answer")
    print("  • Type 'stats' to view database statistics")
    print("  • Type 'examples' to see example questions")
    print("  • Type 'query: <cypher>' to run a custom Cypher query")
    print("  • Type 'quit' to exit")
    print("\n" + "="*70 + "\n")
    
    while True:
        try:
            user_input = input("💬 You: ").strip()
            
            if not user_input:
                continue
            
            if user_input.lower() == 'quit' or user_input.lower() == 'clear':
                print("👋 Goodbye!")
                break
            
            elif user_input.lower() == 'stats':
                show_statistics()
            
            elif user_input.lower() == 'examples':
                print("\n💡 Example Questions:")
                for i, q in enumerate(EXAMPLE_QUESTIONS, 1):
                    print(f"  {i}. {q}")
                print()
            
            elif user_input.lower().startswith('query:'):
                cypher = user_input[6:].strip()
                run_custom_query(cypher)
            
            else:
                ask_question(user_input)
        
        except KeyboardInterrupt:
            print("\n👋 Goodbye!")
            break
        except Exception as e:
            print(f"❌ Error: {str(e)}")
    
    # Cleanup
    db.close()