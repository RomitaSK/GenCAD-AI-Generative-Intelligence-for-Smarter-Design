from flask import Flask, request, jsonify
import requests
import json
import re

app = Flask(__name__)

# -------- RULE ENGINE --------
def rule_extract(prompt):

    teeth = re.search(r'(\d+)\s*teeth', prompt)
    module = re.search(r'module\s*(\d+)', prompt)
    thickness = re.search(r'thickness\s*(\d+)', prompt)

    return {
        "teeth": int(teeth.group(1)) if teeth else None,
        "module": int(module.group(1)) if module else None,
        "thickness": int(thickness.group(1)) if thickness else None
    }


# -------- PARAMETER VALIDATION --------
def validate(data):

    data["teeth"] = max(6, min(data["teeth"], 200))
    data["module"] = max(1, min(data["module"], 10))
    data["thickness"] = max(2, min(data["thickness"], 100))

    return data


# -------- LLM EXTRACTION --------
def ask_llm(prompt):

    system_prompt = """
Extract gear parameters.

Return JSON only:

{
"type":"gear",
"teeth":number,
"module":number,
"thickness":number
}
"""

    try:

        r = requests.post(
            "http://localhost:11434/api/generate",
            json={
                "model": "phi3:mini",
                "prompt": system_prompt + prompt,
                "stream": False,
                "options": {"temperature": 0}
            }
        )

        result = r.json()["response"]

        j = re.search(r"\{.*\}", result, re.DOTALL)

        llm = json.loads(j.group()) if j else {}

    except:
        llm = {}

    rule = rule_extract(prompt)

    final = {
        "type": "gear",
        "teeth": rule["teeth"] or llm.get("teeth", 20),
        "module": rule["module"] or llm.get("module", 2),
        "thickness": rule["thickness"] or llm.get("thickness", 10)
    }

    return validate(final)


# -------- API --------
@app.route("/generate", methods=["POST"])
def generate():

    prompt = request.json["prompt"]

    gear = ask_llm(prompt)

    return jsonify(gear)


# -------- FRONTEND --------
@app.route("/")
def home():

    return """
<!DOCTYPE html>
<html>
<head>
<title>AI CAD Generator</title>

<style>

body{
margin:0;
display:flex;
font-family:Arial;
background:#111;
color:white;
}

#sidebar{
width:360px;
background:#1a1a1a;
padding:20px;
display:flex;
flex-direction:column;
gap:10px;
}

#viewer{
flex:1;
}

input{
padding:8px;
}

button{
background:#00c896;
border:none;
padding:10px;
color:white;
cursor:pointer;
}

button:hover{
background:#00a67c;
}

table{
width:100%;
border-collapse:collapse;
}

td{
border:1px solid #444;
padding:5px;
}

# #preview{
# width:100%;
# border:1px solid #444;
# }

</style>

</head>

<body>

<div id="sidebar">

<h2>GenCAD AI</h2>

<input id="prompt" placeholder="create gear with 40 teeth module 3 thickness 20">

<button onclick="send()">Generate</button>

<button onclick="toggleWire()">Toggle Wireframe</button>

<button onclick="exportSTL()">Export STL</button>

<h3>Dimensions</h3>

<table id="dimTable"></table>

 <h3>Preview</h3>
  
 <img id="preview">

</div>

<div id="viewer"></div>

<script src="https://cdn.jsdelivr.net/npm/three@0.128.0/build/three.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/controls/OrbitControls.js"></script>
<script src="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/exporters/STLExporter.js"></script>

<script>

let scene = new THREE.Scene()

scene.background = new THREE.Color(0x121212)

let camera = new THREE.PerspectiveCamera(
60,
(window.innerWidth-360)/window.innerHeight,
0.1,
2000
)

camera.position.set(80,80,80)

let renderer = new THREE.WebGLRenderer({antialias:true})

renderer.setSize(window.innerWidth-360,window.innerHeight)

document.getElementById("viewer").appendChild(renderer.domElement)

let controls = new THREE.OrbitControls(camera,renderer.domElement)

scene.add(new THREE.AmbientLight(0xffffff,0.6))

let light = new THREE.DirectionalLight(0xffffff,1)

light.position.set(100,100,100)

scene.add(light)

scene.add(new THREE.GridHelper(200,50))

let material = new THREE.MeshStandardMaterial({color:0x0077ff})

let objects=[]

let wire=false

function clearScene(){

objects.forEach(o=>scene.remove(o))

objects=[]

}

function label(text,pos){

let canvas=document.createElement("canvas")

canvas.width=256
canvas.height=64

let ctx=canvas.getContext("2d")

ctx.fillStyle="white"
ctx.font="24px Arial"

ctx.fillText(text,10,40)

let tex=new THREE.CanvasTexture(canvas)

let sprite=new THREE.Sprite(
new THREE.SpriteMaterial({map:tex})
)

sprite.scale.set(20,6,1)

sprite.position.copy(pos)

scene.add(sprite)

objects.push(sprite)

}

function dim(a,b,t){

let geo=new THREE.BufferGeometry().setFromPoints([a,b])

let line=new THREE.Line(
geo,
new THREE.LineBasicMaterial({color:0xff4444})
)

scene.add(line)

objects.push(line)

let mid=new THREE.Vector3().addVectors(a,b).multiplyScalar(0.5)

label(t,mid)

}

function buildGear(data){

clearScene()

let r=(data.teeth*data.module)/2

let t=data.thickness

let base=new THREE.Mesh(
new THREE.CylinderGeometry(r,r,t,64),
material
)

base.rotation.x=Math.PI/2

scene.add(base)

objects.push(base)

for(let i=0;i<data.teeth;i++){

let tooth=new THREE.Mesh(
new THREE.BoxGeometry(data.module*1.5,data.module*2,t),
material
)

let a=(i/data.teeth)*Math.PI*2

tooth.position.x=Math.cos(a)*(r+data.module)

tooth.position.y=Math.sin(a)*(r+data.module)

tooth.rotation.z=a

scene.add(tooth)

objects.push(tooth)

}

let outer=(data.teeth+2)*data.module

dim(
new THREE.Vector3(-r,0,0),
new THREE.Vector3(r,0,0),
"Pitch Dia "+(r*2)
)

dim(
new THREE.Vector3(0,-outer/2,0),
new THREE.Vector3(0,outer/2,0),
"Outer Dia "+outer
)

dim(
new THREE.Vector3(0,0,-t/2),
new THREE.Vector3(0,0,t/2),
"Thickness "+t
)

updateTable(data,r)

capture()

}

function updateTable(data,r){

document.getElementById("dimTable").innerHTML=

`<tr><td>Teeth</td><td>${data.teeth}</td></tr>
<tr><td>Module</td><td>${data.module}</td></tr>
<tr><td>Thickness</td><td>${data.thickness}</td></tr>
<tr><td>Pitch Dia</td><td>${r*2}</td></tr>
<tr><td>Outer Dia</td><td>${(data.teeth+2)*data.module}</td></tr>`

}

 function capture(){

 let img=renderer.domElement.toDataURL()
 
 document.getElementById("preview").src=img

 }

function toggleWire(){

wire=!wire

objects.forEach(o=>{
if(o.material)o.material.wireframe=wire
})

}

function exportSTL(){

let exporter=new THREE.STLExporter()

let data=exporter.parse(scene)

let blob=new Blob([data])

let link=document.createElement("a")

link.href=URL.createObjectURL(blob)

link.download="gear.stl"

link.click()

}

function send(){

let text=document.getElementById("prompt").value

fetch("/generate",{
method:"POST",
headers:{"Content-Type":"application/json"},
body:JSON.stringify({prompt:text})
})
.then(r=>r.json())
.then(d=>buildGear(d))

}

function animate(){

requestAnimationFrame(animate)

renderer.render(scene,camera)

}

animate()

</script>

</body>
</html>
"""


if __name__ == "__main__":
    app.run(debug=True)