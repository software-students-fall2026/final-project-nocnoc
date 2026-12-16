// Runs once, when the mongo volume is first created. game-web signs in as this
// user, not as root, and readWriteAnyDatabase means a new database name needs no
// new grant.
db.getSiblingDB("admin").createUser({
  user: process.env.MONGO_APP_USER,
  pwd: process.env.MONGO_APP_PASSWORD,
  roles: [{ role: "readWriteAnyDatabase", db: "admin" }],
});
