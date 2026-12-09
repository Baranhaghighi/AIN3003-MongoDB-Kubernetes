# AIN3003 – MongoDB and Kubernetes Bookstore Application

## Table of Contents

1. [Introduction](#1-introduction)
2. [Technologies Used](#2-technologies-used)
3. [Project Structure](#3-project-structure)
4. [MongoDB Configuration and Credentials](#4-mongodb-configuration-and-credentials)
5. [Python and Flask API](#5-python-and-flask-api)
6. [Docker Configuration](#6-docker-configuration)
7. [Kubernetes Deployment](#7-kubernetes-deployment)
8. [Docker Hub Publishing](#8-docker-hub-publishing)
9. [CRUD API Testing](#9-crud-api-testing)
10. [Service Discovery and Verification](#10-service-discovery-and-verification)
11. [Conclusion](#11-conclusion)

## 1. Introduction

This project was developed for the AIN3003 Database Systems and Cloud Computing course at Bahçeşehir University.

The objective is to build a Python application that communicates with MongoDB and deploy it on Kubernetes. Flask provides the REST API, PyMongo connects the application to MongoDB, and Docker packages the application into a container.

The application uses a MongoDB database named `BOOKSTORE` and a `books` collection. It supports create, read, update, and delete (CRUD) operations.

## 2. Technologies Used

- Python 3.11
- Flask 3.1.2
- PyMongo 4.15.3
- MongoDB 7.0
- Docker
- Kubernetes
- Kind (Kubernetes in Docker)
- Gunicorn

## 3. Project Structure

```text
AIN3003-MongoDB-Kubernetes/
├── app/
│   ├── app.py
│   └── requirements.txt
├── database/
│   ├── bookstore.json
│   ├── bookstore_2.json
│   ├── books_combined.json
│   └── bookstore.zip
├── k8s/
│   ├── api.yaml
│   └── mongo-statefulset.yaml
├── Dockerfile
├── README.md
└── .gitignore
```

## 4. MongoDB Configuration and Credentials

MongoDB runs in the Kubernetes cluster as a StatefulSet named `mongodb-stateful`.

| Setting | Value |
|---|---|
| Database | `BOOKSTORE` |
| Collection | `books` |
| MongoDB image | `mongo:7.0` |
| Kubernetes storage | 2 GiB persistent volume claim |
| MongoDB port | `27017` |
| Kubernetes Services | `mongodb`, `mongodb-headless` |

The assignment specifies the demonstration credentials `admin/admin`. The manifests do not store these values directly. Instead, both the MongoDB StatefulSet and Flask Deployment read the required values from a Kubernetes Secret named `mongodb-secret`.

**Create the Secret before applying either Kubernetes manifest.** Run this command from the repository root in a Bash-compatible terminal:

```bash
kubectl create secret generic mongodb-secret \
  --from-literal=MONGO_INITDB_ROOT_USERNAME=admin \
  --from-literal=MONGO_INITDB_ROOT_PASSWORD=admin \
  --from-literal=MONGO_URI='mongodb://admin:admin@mongodb:27017/?authSource=admin' \
  --dry-run=client -o yaml | kubectl apply -f -
```

The credentials are fixed by the course assignment and are for this classroom project only. They are not suitable for a real production deployment. Kubernetes Secrets provide a better configuration boundary than committing credentials in YAML, but production environments also require appropriate cluster access controls and secret-management practices.

## 5. Python and Flask API

The application source code is in `app/app.py`. Flask handles HTTP requests and PyMongo performs database operations.

The application requires the `MONGO_URI` environment variable. It deliberately does not contain a fallback username, password, or connection string in the source code.

### API Endpoints

| HTTP method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | Displays API information |
| GET | `/health` | Checks the MongoDB connection |
| GET | `/books` | Returns all books |
| GET | `/books/<id>` | Returns one book |
| POST | `/books` | Creates a book |
| PUT | `/books/<id>` | Updates a book |
| DELETE | `/books/<id>` | Deletes a book |

The API validates book IDs and incoming JSON data. Database errors are logged by the application and a generic error message is returned to the API client.

### Running the Flask application locally

For local development, set `MONGO_URI` to a MongoDB instance reachable from your computer. For example, if MongoDB is exposed locally on port 27017 and uses the assignment credentials:

```bash
export MONGO_URI='mongodb://admin:admin@localhost:27017/?authSource=admin'
pip install -r app/requirements.txt
python app/app.py
```

The Kubernetes connection string is different: it uses the in-cluster Service DNS name `mongodb`, which is only resolvable from within the cluster.

## 6. Docker Configuration

The root-level `Dockerfile` packages the Flask application. It uses Python 3.11 Slim, installs the dependencies from `app/requirements.txt`, and starts the service with Gunicorn.

Build the updated image from the repository root:

```bash
docker build -t bookstore-api:v3 .
```

For a local Kind cluster named `bookstore`, load the image into the cluster:

```bash
kind load docker-image bookstore-api:v3 --name bookstore
```

## 7. Kubernetes Deployment

The Kubernetes resource definitions are in the `k8s/` directory. Run the commands below from the repository root. The Secret must be created first as described in [Section 4](#4-mongodb-configuration-and-credentials).

### 7.1 Deploy MongoDB

Apply the MongoDB Services and StatefulSet:

```bash
kubectl apply -f k8s/mongo-statefulset.yaml
kubectl rollout status statefulset/mongodb-stateful
```

The StatefulSet uses a persistent volume claim mounted at `/data/db`. The `mongodb` ClusterIP Service provides the stable network endpoint used by the Flask application. The `mongodb-headless` Service is associated with the StatefulSet.

### 7.2 Import the BOOKSTORE dataset

After the MongoDB pod is ready, copy the combined dataset into the pod:

```bash
kubectl cp database/books_combined.json mongodb-stateful-0:/tmp/books_combined.json
```

Import the JSON array into `BOOKSTORE.books`:

```bash
kubectl exec mongodb-stateful-0 -- mongoimport \
  -u admin -p admin --authenticationDatabase admin \
  --db BOOKSTORE --collection books \
  --file /tmp/books_combined.json --jsonArray --drop
```

The `--jsonArray` option tells `mongoimport` that the file contains a JSON array. The `--drop` option deletes and recreates the target collection before importing. Use it for initial dataset setup or when you intentionally want to replace the collection; do not rerun it if you need to preserve records added or updated through the API.

Check the imported record count:

```bash
kubectl exec mongodb-stateful-0 -- mongosh \
  -u admin -p admin --authenticationDatabase admin --quiet \
  --eval 'db.getSiblingDB("BOOKSTORE").books.countDocuments()'
```

The included combined dataset is expected to contain **59 records**.

### 7.3 Build and deploy the Flask API

Build and load the application image:

```bash
docker build -t bookstore-api:v3 .
kind load docker-image bookstore-api:v3 --name bookstore
```

Apply the API Deployment and Service:

```bash
kubectl apply -f k8s/api.yaml
kubectl rollout status deployment/bookstore-api
```

The API Deployment obtains `MONGO_URI` from the `mongodb-secret` Secret. The application connects to MongoDB using the Kubernetes Service name `mongodb`, not a pod IP address.

If you rebuild the image later without changing its tag, reload it into Kind and restart the Deployment so the pod uses the rebuilt image:

```bash
kind load docker-image bookstore-api:v3 --name bookstore
kubectl rollout restart deployment/bookstore-api
kubectl rollout status deployment/bookstore-api
```

### 7.4 Access the API

Forward local port 5002 to the API Service's port 5000:

```bash
kubectl port-forward service/bookstore-api 5002:5000
```

Keep the port-forward command running. In a second terminal, test the API:

```bash
curl http://127.0.0.1:5002/
curl http://127.0.0.1:5002/health
```

The health endpoint should return HTTP 200 with a response indicating that the database is connected.

## 8. Docker Hub Publishing

Publishing to Docker Hub is optional for the local Kind workflow described above. To publish the image, sign in:

```bash
docker login
```

Tag the image with your Docker Hub username:

```bash
docker tag bookstore-api:v3 YOUR_DOCKERHUB_USERNAME/bookstore-api:v3
```

Push it:

```bash
docker push YOUR_DOCKERHUB_USERNAME/bookstore-api:v3
```

Replace `YOUR_DOCKERHUB_USERNAME` with your Docker Hub username. If you want a Kubernetes cluster to pull the published image, update the `image` field in `k8s/api.yaml` to the full Docker Hub image name. The local Kind setup instead uses the image loaded directly into the cluster.

## 9. CRUD API Testing

Run the port-forward command from Section 7.4 before using these examples.

### Create a book

```bash
curl -X POST http://127.0.0.1:5002/books \
  -H "Content-Type: application/json" \
  -d '{"title":"Example Book","author":"Example Author","price":19.99}'
```

The response includes the ID of the created book. Use that ID in the following requests.

### Read all books

```bash
curl http://127.0.0.1:5002/books
```

### Read one book

```bash
curl http://127.0.0.1:5002/books/BOOK_ID
```

Replace `BOOK_ID` with the ID returned by the create request.

### Update a book

```bash
curl -X PUT http://127.0.0.1:5002/books/BOOK_ID \
  -H "Content-Type: application/json" \
  -d '{"price":25.99}'
```

### Delete a book

```bash
curl -X DELETE http://127.0.0.1:5002/books/BOOK_ID
```

These requests demonstrate the create, read, update, and delete operations provided by the Flask API.

## 10. Service Discovery and Verification

The Flask application connects to MongoDB through the Kubernetes Service named `mongodb`. Kubernetes DNS resolves the Service name to its cluster network address, so the application does not need to know the MongoDB pod's IP address.

The project was previously tested in a Kubernetes environment. The recorded checks included:

- Flask API pod and MongoDB StatefulSet pod running.
- MongoDB Services and Flask API Service created.
- Persistent volume claim in the Bound state.
- MongoDB health check reporting a successful connection.
- Dataset count of 59 books.
- CRUD requests tested, including creation, reading, updating, and deletion of a temporary test record.

To inspect the current cluster state, run:

```bash
kubectl get pods
kubectl get services
kubectl get statefulsets
kubectl get deployments
kubectl get pvc
```

To check the API's database connection:

```bash
curl http://127.0.0.1:5002/health
```

A successful health response has this structure:

```json
{
  "database": "connected",
  "status": "healthy"
}
```

The verification notes above describe previously recorded project tests. Run the commands in your own environment to confirm the current deployment state.

## 11. Conclusion

This project demonstrates how a Python Flask REST API can connect to MongoDB and run as a containerized application on Kubernetes. The implementation includes MongoDB StatefulSet deployment with persistent storage, Kubernetes Services for service discovery, a Flask API with CRUD endpoints, Docker packaging, and configuration through environment variables and a Kubernetes Secret.
