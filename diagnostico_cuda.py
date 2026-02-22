"""
Script de diagnóstico para CUDA y TensorRT
Ejecutar en el venv para verificar la instalación
"""
import sys
print("=" * 60)
print("DIAGNÓSTICO CUDA Y TENSORRT")
print("=" * 60)

# 1. Verificar Python
print(f"\n1. Python: {sys.version}")

# 2. Verificar PyTorch y CUDA
print("\n2. PyTorch y CUDA:")
try:
    import torch
    print(f"   ✓ PyTorch instalado: {torch.__version__}")
    print(f"   ✓ CUDA disponible en PyTorch: {torch.cuda.is_available()}")
    if torch.cuda.is_available():
        print(f"   ✓ Versión CUDA: {torch.version.cuda}")
        print(f"   ✓ Dispositivos CUDA: {torch.cuda.device_count()}")
        print(f"   ✓ GPU: {torch.cuda.get_device_name(0)}")
    else:
        print("   ✗ CUDA NO disponible en PyTorch")
        print("   → Instalaste la versión CPU de PyTorch")
except ImportError:
    print("   ✗ PyTorch NO instalado")

# 3. Verificar TensorRT
print("\n3. TensorRT:")
try:
    import tensorrt as trt
    print(f"   ✓ TensorRT instalado: {trt.__version__}")
    
    # Intentar crear logger
    try:
        logger = trt.Logger(trt.Logger.WARNING)
        print(f"   ✓ Logger TensorRT creado correctamente")
    except Exception as e:
        print(f"   ✗ Error creando logger: {e}")
    
    # Intentar crear runtime
    try:
        runtime = trt.Runtime(logger)
        print(f"   ✓ Runtime TensorRT creado correctamente")
    except Exception as e:
        print(f"   ✗ Error creando runtime: {e}")
        
except ImportError:
    print("   ✗ TensorRT NO instalado")
    print("   → Necesitas instalar: pip install tensorrt")

# 4. Verificar CUDA toolkit
print("\n4. CUDA Toolkit:")
import os
import subprocess

cuda_path = os.environ.get('CUDA_PATH')
if cuda_path:
    print(f"   ✓ CUDA_PATH: {cuda_path}")
else:
    print("   ✗ CUDA_PATH no configurado")

try:
    result = subprocess.run(['nvcc', '--version'], capture_output=True, text=True)
    if result.returncode == 0:
        print(f"   ✓ nvcc encontrado:")
        for line in result.stdout.split('\n'):
            if 'release' in line.lower():
                print(f"     {line.strip()}")
    else:
        print("   ✗ nvcc no encontrado")
except FileNotFoundError:
    print("   ✗ nvcc no encontrado en PATH")

# 5. Verificar nvidia-smi
print("\n5. GPU NVIDIA:")
try:
    result = subprocess.run(['nvidia-smi'], capture_output=True, text=True)
    if result.returncode == 0:
        print("   ✓ nvidia-smi funciona:")
        lines = result.stdout.split('\n')
        for line in lines[:15]:  # Primeras 15 líneas
            if line.strip():
                print(f"     {line}")
    else:
        print("   ✗ nvidia-smi falló")
except FileNotFoundError:
    print("   ✗ nvidia-smi no encontrado")
    print("   → Drivers NVIDIA no instalados correctamente")

# 6. Verificar Ultralytics
print("\n6. Ultralytics:")
try:
    import ultralytics
    print(f"   ✓ Ultralytics instalado: {ultralytics.__version__}")
except ImportError:
    print("   ✗ Ultralytics NO instalado")

# 7. Variables de entorno importantes
print("\n7. Variables de entorno:")
important_vars = ['CUDA_PATH', 'CUDA_HOME', 'PATH', 'LD_LIBRARY_PATH']
for var in important_vars:
    value = os.environ.get(var)
    if value:
        if var == 'PATH':
            # Mostrar solo rutas relacionadas con CUDA
            paths = value.split(';')
            cuda_paths = [p for p in paths if 'cuda' in p.lower() or 'nvidia' in p.lower()]
            if cuda_paths:
                print(f"   ✓ {var} (rutas CUDA/NVIDIA):")
                for p in cuda_paths[:3]:
                    print(f"     - {p}")
        else:
            print(f"   ✓ {var}: {value}")
    else:
        print(f"   ✗ {var}: No configurado")

print("\n" + "=" * 60)
print("RESUMEN DEL DIAGNÓSTICO")
print("=" * 60)

# Resumen
issues = []
recommendations = []

try:
    import torch
    if not torch.cuda.is_available():
        issues.append("PyTorch no detecta CUDA")
        recommendations.append("Reinstalar PyTorch con soporte CUDA: pip uninstall torch && pip install torch torchvision --index-url https://download.pytorch.org/whl/cu121")
except:
    issues.append("PyTorch no instalado")
    recommendations.append("Instalar PyTorch con CUDA: pip install torch torchvision --index-url https://download.pytorch.org/whl/cu121")

try:
    import tensorrt
except:
    issues.append("TensorRT no instalado")
    recommendations.append("Instalar TensorRT: pip install tensorrt")

if not os.environ.get('CUDA_PATH'):
    issues.append("Variable CUDA_PATH no configurada")
    recommendations.append("Configurar CUDA_PATH apuntando a tu instalación CUDA")

if issues:
    print("\n⚠️  PROBLEMAS ENCONTRADOS:")
    for i, issue in enumerate(issues, 1):
        print(f"   {i}. {issue}")
    
    print("\n✅ RECOMENDACIONES:")
    for i, rec in enumerate(recommendations, 1):
        print(f"   {i}. {rec}")
else:
    print("\n✅ TODO CONFIGURADO CORRECTAMENTE")
    print("   Si sigues teniendo errores con .engine, verifica:")
    print("   - Que los archivos .engine sean compatibles con tu GPU")
    print("   - Que los archivos .engine se crearon con la misma versión de TensorRT")

print("\n" + "=" * 60)
