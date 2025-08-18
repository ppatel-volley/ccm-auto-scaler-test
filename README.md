# ccm-auto-scaler-test

## Development Setup

### Prerequisites
- Python 3.8 or higher
- pip

### Setting up the development environment

1. Create a virtual environment:
   ```bash
   python -m venv venv
   ```

2. Activate the virtual environment:
   
   **Windows:**
   ```bash
   venv\Scripts\activate
   ```
   
   **macOS/Linux:**
   ```bash
   source venv/bin/activate
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

4. Deactivate the virtual environment when done:
   ```bash
   deactivate
   ```

### AWS Credentials Setup

Before using the tool, you need to configure AWS credentials with access to GameLift Streams. You can do this in several ways:

1. **AWS CLI Configuration** (recommended):
   ```bash
   aws configure
   ```

2. **Environment Variables**:
   ```bash
   export AWS_ACCESS_KEY_ID=your_access_key
   export AWS_SECRET_ACCESS_KEY=your_secret_key
   export AWS_REGION=us-east-2
   ```

3. **AWS Profile** (for multiple accounts):
   ```bash
   aws configure --profile your-profile-name
   # Then use: python gls-scaler.py --profile your-profile-name
   ```

**Required Permissions:**
Your AWS credentials need the following GameLift Streams permissions:
- `gameliftstreams:GetStreamGroup`
- `gameliftstreams:ListStreamSessions`
- `gameliftstreams:UpdateStreamGroup`

**Documentation:**
- [AWS CLI Configuration Guide](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-quickstart.html)
- [AWS GameLift Streams IAM Permissions](https://docs.aws.amazon.com/gameliftstreams/latest/developerguide/security-iam.html)

## Usage

### GameLift Streams Auto Scaler

The `gls-scaler.py` script automatically scales AWS GameLift Streams AlwaysOn capacity based on active sessions.

#### Basic Usage

```bash
python gls-scaler.py --stream-group-id sg-2XbXmy9vu
```

#### Command Line Options

- `--stream-group-id`: Stream group ID to manage (default: sg-2XbXmy9vu)
- `--primary-location`: Location to set AlwaysOn capacity (default: us-east-1)
- `--buffer`: Buffer to add on top of active sessions (default: 2)
- `--set-capacity`: Override auto-scaling and set exact capacity value
- `--apply`: Apply changes (without this flag, runs in dry-run mode)
- `--profile`: AWS profile to use (optional)
- `--region`: AWS region to use (optional)

#### Examples

**Dry run (default behavior):**
```bash
python gls-scaler.py --stream-group-id sg-2XbXmy9vu
```

**Auto-scale based on active sessions + buffer:**
```bash
python gls-scaler.py --stream-group-id sg-2XbXmy9vu --apply
```

**Set specific capacity (manual override):**
```bash
python gls-scaler.py --stream-group-id sg-2XbXmy9vu --set-capacity 4 --apply
```

**Use custom buffer and location:**
```bash
python gls-scaler.py --stream-group-id sg-2XbXmy9vu --buffer 5 --primary-location us-west-2 --apply
```

#### Stream Session States

The script counts sessions in these states as "active" and consuming capacity:
- `ACTIVE` - Stream is ready and can host clients
- `CONNECTED` - Stream is actively connected with a client
- `ACTIVATING` - Stream is being prepared
- `PENDING_CLIENT_RECONNECTION` - Client disconnected, stream waiting for reconnection
- `RECONNECTING` - Stream is reconnecting a client

#### Stream Class Normalization

For stream classes ending with "high" (e.g., gen4n_high), capacity values must be even numbers. The script automatically rounds up odd values to the next even number.