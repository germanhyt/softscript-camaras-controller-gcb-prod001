from ultralytics import YOLO

model = YOLO("placas.pt")
model.export(
    format="engine",
    dynamic=True,  
    batch=1
)