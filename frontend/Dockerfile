FROM node:18-alpine AS builder

WORKDIR /app

# Copy package files
COPY package*.json ./

# Install dependencies
RUN npm install

# Copy source code
COPY . .

# Build production bundle
RUN npm run build

# Verify build output exists
RUN test -d dist || (echo "Build failed: dist directory not found" && exit 1)

# Production stage
FROM nginx:alpine

# Install curl for health checks
RUN apk add --no-cache curl

# Copy built app from builder
COPY --from=builder /app/dist /usr/share/nginx/html

# Bust cache with build timestamp
ARG CACHEBUSTER=1

# Copy nginx config
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Expose port
EXPOSE 5174

# Health check
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:5174/ || exit 1

# Start nginx in foreground
CMD ["nginx", "-g", "daemon off;"]
