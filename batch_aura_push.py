from neo4j import GraphDatabase
import json

# --- Neo4j connection ---
# testing.dl32 account
NEO4J_URI='neo4j+s://82f3e046.databases.neo4j.io'
NEO4J_USER='neo4j'
NEO4J_PASSWORD='NLOtmWkAHGsnvEnkrHTtA7cr6Sw9SiU87xWMpd6MbVI'

driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))

def push_floorplan_graph(tx, image_summary):
    image_id = image_summary["image_id"]
    width = image_summary["width"]
    height = image_summary["height"]

    # Create FloorPlan node
    fp_res = tx.run(
        "MERGE (f:FloorPlan {image_id:$image_id}) "
        "SET f.width=$width, f.height=$height "
        "RETURN id(f) as id",
        {"image_id": image_id, "width": width, "height": height}
    ).single()
    fp_id = fp_res["id"]

    # Rooms + symbols + distances
    for room in image_summary["rooms"]:
        # Room node
        room_res = tx.run(
            "MERGE (r:Room {room_id:$room_id}) "
            "SET r.class=$class, r.polygon=$polygon "
            "RETURN id(r) as id",
            {"room_id": room["room_id"], "class": room["room_class"],
             "polygon": json.dumps(room["polygon"])}
        ).single()
        r_id = room_res["id"]

        # Connect FloorPlan -> Room
        tx.run(
            "MATCH (f),(r) WHERE id(f)=$fp_id AND id(r)=$r_id "
            "MERGE (f)-[:HAS_ROOM]->(r)",
            {"fp_id": fp_id, "r_id": r_id}
        )

        # Symbols inside room
        for sym in room.get("symbols", []):
            s_res = tx.run(
                "MERGE (s:Symbol {symbol_id:$symbol_id}) "
                "SET s.class=$class, s.center=$center, s.bbox=$bbox, s.conf=$conf "
                "RETURN id(s) as id",
                {"symbol_id": sym["symbol_id"], "class": sym["symbol_class"],
                 "center": json.dumps(sym["center"]),
                 "bbox": json.dumps(sym["bbox"]),
                 "conf": sym["conf"]}
            ).single()
            s_id = s_res["id"]

            # Connect Room -> Symbol
            tx.run(
                "MATCH (r),(s) WHERE id(r)=$r_id AND id(s)=$s_id "
                "MERGE (r)-[:HAS_SYMBOL]->(s)",
                {"r_id": r_id, "s_id": s_id}
            )

        # Distances
        for d in room.get("distances", []):
            tx.run(
                "MATCH (s1:Symbol {symbol_id:$s1}), (s2:Symbol {symbol_id:$s2}) "
                "MERGE (s1)-[:DISTANCE_TO {distance_px:$dist}]->(s2)",
                {"s1": d["symbol_1"], "s2": d["symbol_2"], "dist": d["distance_px"]}
            )

    # --- Unassigned symbols ---
    for sym in image_summary.get("unassigned_symbols", []):
        s_res = tx.run(
            "MERGE (s:Symbol {symbol_id:$symbol_id}) "
            "SET s.class=$class, s.center=$center, s.bbox=$bbox, s.conf=$conf "
            "RETURN id(s) as id",
            {"symbol_id": sym["symbol_id"], "class": sym["symbol_class"],
             "center": json.dumps(sym["center"]),
             "bbox": json.dumps(sym["bbox"]),
             "conf": sym["conf"]}
        ).single()
        s_id = s_res["id"]

        # Connect directly to FloorPlan with :UNASSIGNED_SYMBOL
        tx.run(
            "MATCH (f),(s) WHERE id(f)=$fp_id AND id(s)=$s_id "
            "MERGE (f)-[:UNASSIGNED_SYMBOL]->(s)",
            {"fp_id": fp_id, "s_id": s_id}
        )

def push_combined_summary_to_neo4j(json_path, clean_existing=True):
    with open(json_path, "r") as f:
        data = json.load(f)

    with driver.session() as session:
        if clean_existing:
            session.run("MATCH (n) DETACH DELETE n")

        for image_summary in data.get("images", []):
            session.execute_write(push_floorplan_graph, image_summary)
# --- Load combined JSON and push ---
# if __name__ == "__main__":
#     json_file = "processed\combined_floorplan_summary.json"  # Your summary JSON
#     with open(json_file) as f:
#         data = json.load(f)
    

#     with driver.session() as session:
#         print("Cleaning up previous data...")
#         session.run("MATCH (n) DETACH DELETE n")
#         for image_summary in data.get("images", []):
#             session.execute_write(push_floorplan_graph, image_summary)

#     print("✅ Floor plan successfully pushed to Neo4j Aura.")
