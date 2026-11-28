# AIN3003 – MongoDB and Kubernetes Bookstore Application

## 1. Introduction

This project was developed for the AIN-3003 Database Systems and Cloud Computing course at Bahçeşehir University.

The main goal of the project is to build a Python application that communicates with MongoDB and run it on Kubernetes. I used Flask to create the API, PyMongo to connect the application to the database, and Docker to package the application into a container.

The application works with a MongoDB database called `BOOKSTORE`, which stores book records. It supports the basic database operations: creating, reading, updating, and deleting books.

## 2. Technologies Used

The following technologies were used during development:

- Python 3.11
- Flask 3.1.2
- PyMongo 4.15.3
- MongoDB 7.0
- Docker
- Kubernetes
- Kind (Kubernetes in Docker)
- Gunicorn

## 3. Project Structure

The project is organized into separate folders to keep the application code, database files, and Kubernetes configurations together.

```text
AIN3003-MongoDB-Kubernetes/
│
├── app/
│   ├── app.py
│   └── requirements.txt
│
├── database/
│   ├── bookstore.json
│   ├── bookstore_2.json
│   ├── books_combined.json
│   └── bookstore.zip
│
├── k8s/
│   ├── api.yaml
│   └── mongo-statefulset.yaml
│
├── Dockerfile
├── README.md
└── .gitignore
```

## 4. MongoDB Setup

MongoDB runs inside the Kubernetes cluster using a StatefulSet named `mongodb-stateful`.

The database configuration uses the following settings:

- Database name: `BOOKSTORE`
- Username: `admin`
- Password: `admin`
- MongoDB image: `mongo:7.0`
- Persistent storage: 2 GiB
- Database storage directory: `/data/db`

A persistent volume claim is used to store the database files. This means the data is not tied only to the lifetime of the MongoDB pod.

Two Services are also configured:

- `mongodb`: A ClusterIP Service that allows the Flask application to connect to MongoDB.
- `mongodb-headless`: A headless Service used by the MongoDB StatefulSet.

Both Services use port `27017`.

## 5. Python and Flask Application

The main application is located in `app/app.py`.

Flask is used to handle HTTP requests, while PyMongo is responsible for communicating with MongoDB.

The application uses the `MONGO_URI` environment variable for its database connection. Inside Kubernetes, the connection uses the Service name `mongodb` instead of a fixed pod IP address.

### API Endpoints

| HTTP Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | Displays API information |
| GET | `/health` | Checks the database connection |
| GET | `/books` | Returns all books |
| GET | `/books/<id>` | Returns a specific book |
| POST | `/books` | Adds a new book |
| PUT | `/books/<id>` | Updates an existing book |
| DELETE | `/books/<id>` | Deletes a book |

The API also checks book IDs and validates incoming JSON data before performing database operations.

## 6. Docker Configuration

The application is containerized using the Dockerfile in the project root.

The Dockerfile uses Python 3.11 Slim as its base image. It installs the required packages, copies the application files into the container, and starts the application using Gunicorn.

To build the Docker image, run:

```bash
docker build -t bookstore-api:v2 .
```

For the local Kind environment, the image is loaded into the Kubernetes cluster using:

```bash
kind load docker-image bookstore-api:v2 --name bookstore
```

## 7. Kubernetes Deployment

The Kubernetes configuration files are stored in the `k8s` directory.

### 7.1 Deploy MongoDB

Apply the MongoDB configuration:

```bash
kubectl apply -f k8s/mongo-statefulset.yaml
```

Wait for the StatefulSet to become ready:

```bash
kubectl rollout status statefulset/mongodb-stateful
```

### 7.2 Import the BOOKSTORE Dataset

After MongoDB is ready, import the dataset from the `database/books_combined.json` file.

Copy the JSON file into the MongoDB pod:

```bash
kubectl cp database/books_combined.json mongodb-stateful-0:/tmp/books_combined.json
```

Import the records into the `BOOKSTORE.books` collection:

```bash
kubectl exec mongodb-stateful-0 -- mongoimport -u admin -p admin --authenticationDatabase admin --db BOOKSTORE --collection books --file /tmp/books_combined.json --jsonArray --drop
```

The `--jsonArray` option tells `mongoimport` that the file contains a JSON array. The `--drop` option replaces the existing `books` collection before importing, so this command is intended for the initial dataset setup or when you deliberately want to replace that collection. Do not rerun it if you want to keep records added or changed later through the API.

Verify the number of imported books:

```bash
kubectl exec mongodb-stateful-0 -- mongosh -u admin -p admin --authenticationDatabase admin --quiet --eval 'db.getSiblingDB("BOOKSTORE").books.countDocuments()'
```

For the included dataset, the expected result is `59`.

### 7.3 Deploy the Flask Application

First, build and load the Docker image:

```bash
docker build -t bookstore-api:v2 .
kind load docker-image bookstore-api:v2 --name bookstore
```

Then apply the API configuration:

```bash
kubectl apply -f k8s/api.yaml
```

Check the deployment:

```bash
kubectl rollout status deployment/bookstore-api
```

### 7.4 Access the Application

To access the API from the local environment, use port forwarding:

```bash
kubectl port-forward service/bookstore-api 5002:5000
```

Keep this terminal running and open another terminal to test the API.

Open the following address or use curl:

```bash
curl http://127.0.0.1:5002/
```

Check the database connection:

```bash
curl http://127.0.0.1:5002/health
```

## 8. Docker Hub Image Publishing

The image can also be published to Docker Hub.

First, sign in:

```bash
docker login
```

Tag the image using your Docker Hub username:

```bash
docker tag bookstore-api:v2 YOUR_DOCKERHUB_USERNAME/bookstore-api:v2
```

Push the image:

```bash
docker push YOUR_DOCKERHUB_USERNAME/bookstore-api:v2
```

Replace `YOUR_DOCKERHUB_USERNAME` with your actual Docker Hub username.

For a cluster that downloads the image from Docker Hub, the image field in `k8s/api.yaml` must be changed to the published image name.

The local Kind deployment uses a locally loaded image. Publishing the image to Docker Hub is a separate step.

## 9. Testing CRUD Operations

The API provides four main database operations.

The following examples can be used to test them after starting port forwarding.

### Create a Book

```bash
curl -X POST http://127.0.0.1:5002/books \
-H "Content-Type: application/json" \
-d '{"title":"Example Book","author":"Example Author","price":19.99}'
```

### Read All Books

```bash
curl http://127.0.0.1:5002/books
```

### Read One Book

```bash
curl http://127.0.0.1:5002/books/BOOK_ID
```

Replace `BOOK_ID` with the ID returned when creating the book.

### Update a Book

```bash
curl -X PUT http://127.0.0.1:5002/books/BOOK_ID \
-H "Content-Type: application/json" \
-d '{"price":25.99}'
```

### Delete a Book

```bash
curl -X DELETE http://127.0.0.1:5002/books/BOOK_ID
```

These operations allow the application to manage book records directly through the Flask API.

## 10. Service Discovery and Verification

The Flask application connects to MongoDB through the Kubernetes Service named `mongodb`.

Instead of using a fixed IP address for the MongoDB pod, the application uses the Service name. Kubernetes DNS resolves this name to the appropriate Service address.

The connection was tested from inside the Flask API pod using PyMongo. The MongoDB ping command returned a successful response.

The Flask health endpoint also returned:

```json
{
  "database": "connected",
  "status": "healthy"
}
```

The deployed environment was checked, and the following resources were running:

- One Flask API pod
- One MongoDB StatefulSet pod
- One MongoDB ClusterIP Service
- One MongoDB headless Service
- One Flask API Service
- One bound 2 GiB persistent volume claim

The application and database connection were successfully verified in the Kubernetes environment.

## 11. Conclusion

This project provided practical experience with connecting a Python application to MongoDB and deploying it using Kubernetes.

The final setup includes a Flask REST API, MongoDB with persistent storage, Docker containerization, Kubernetes deployment resources, and Service-based communication between the application and database.

It demonstrates how these technologies can work together to create and run a containerized database application.