# #!/usr/bin/python3
# import csv, json
# from geojson import Feature, FeatureCollection, Point
# features = []

# with open('data.tsv', newline='') as csvfile:
#     reader = csv.reader(csvfile, delimiter='\t')
#     data = csvfile.readlines()
#     for line in data[1:len(data)-1]:
#         line.strip()
#         row = line.split("\t")
        
#         # skip the rows where speed is missing
#         print(row)
#         x = row[0]
#         y = row[1]
#         speed = row[2]
#         if speed is None or speed == "":
#             continue
     
#         try:
#             latitude, longitude = map(float, (y, x))
#             features.append(
#                 Feature(
#                     geometry = Point((longitude,latitude)),
#                     properties = {
#                         'speed': (int(speed))
#                     }
#                 )
#             )
#         except ValueError:
#             continue

# collection = FeatureCollection(features)
# with open("data.geojson", "w") as f:
#     f.write('%s' % collection)

#!/usr/bin/python3
import csv
import json
from geojson import Feature, FeatureCollection, Point

features = []

with open('data.tsv', newline='') as csvfile:
    reader = csv.reader(csvfile, delimiter='\t')
    header = next(reader)  # skip header row if present

    for row in reader:
        # row example: ['2023-01-05 15:06:46', '45.503685', '-122.43055', '5.6']
        if len(row) < 4:
            continue  # skip incomplete rows

        latitude = row[1].strip()
        longitude = row[2].strip()
        speed = row[3].strip()

        if speed == "":
            continue  # skip rows with missing speed

        try:
            lat = float(latitude)
            lon = float(longitude)
            spd = float(speed)

            features.append(
                Feature(
                    geometry=Point((lon, lat)),
                    properties={
                        'speed': spd
                    }
                )
            )
        except ValueError:
            # skip rows with invalid float conversion
            continue

collection = FeatureCollection(features)

with open("data.geojson", "w") as f:
    json.dump(collection, f, indent=2)
